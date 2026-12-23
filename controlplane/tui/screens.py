"""Wizard screens: Welcome -> Source -> Providers -> Profile -> Review.

Profile opens a modal to edit the mode package, either for this project only or for the whole catalog.
"""

from __future__ import annotations

import asyncio
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Footer, Input, Select, Static, Switch

from ..catalog import (
    Catalog,
    CatalogError,
    Entry,
    Key,
    Mode,
    PROVIDER_FOLDERS,
    default_keys,
    effective_keys,
    mode_resolutions,
    package_references,
    save_mode,
    set_override,
)
from ..engine import (
    ControlPlaneError,
    PlannedChange,
    ProjectState,
    adopt_project,
    apply_project,
    clean_project,
    clone_project,
    create_project,
    desired_links,
    get_project_overrides,
    plan_project,
    save_project_overrides,
    set_providers,
)
from .folder_picker import pick_folder
from .tokens import COLORS

TOTAL_STEPS = 5
PROVIDER_LABELS = {"standard": "Standard", "claude": "Claude"}
FOLDER_FIELDS = {"path", "dest", "parent"}
NEW_FOLDER_FIELDS = {"dest", "parent"}

SOURCE_FIELDS = {
    "load": (
        "Carica progetto esistente",
        "Carica progetto",
        (("path", "Percorso del repository", r"C:\work\my-repo"),),
    ),
    "clone": (
        "Clona repository",
        "Clona e carica",
        (
            ("url", "URL del repository", "https://host/org/repo.git"),
            ("dest", "Cartella di destinazione", r"C:\work\repo"),
        ),
    ),
    "create": (
        "Crea nuovo repository locale",
        "Crea e carica",
        (
            ("name", "Nome del repository", "my-new-repo"),
            ("parent", "Cartella padre", r"C:\work"),
        ),
    ),
}

REFERENCE_REASONS = {
    "missing": "non trovato nel catalogo",
    "missing_section": "sezione assente nel catalogo",
}

ACTION_COLOURS = {
    "create": COLORS["success"],
    "update": COLORS["success"],
    "remove": COLORS["warning"],
    "drop": COLORS["warning"],
    "conflict": COLORS["error"],
}

ENGINE_ERRORS = (ControlPlaneError, CatalogError, OSError)


@dataclass
class ProjectInfo:
    name: str
    path: str
    branch: str = "-"
    providers: tuple[str, ...] = ("standard",)


@dataclass(frozen=True)
class PackageChoice:
    scope: str  # "catalog" rewrites the mode file; "project" affects only the current project
    overrides: dict[Key, bool]


class ProjectCard(Vertical):
    DEFAULT_CSS = """
    ProjectCard {
        width: 40;
        height: auto;
        padding: $space-xs $space-sm;
        background: $panel;
        border: round $border;
    }
    """

    def compose(self) -> ComposeResult:
        yield Static("", id="card-name", classes="text-heading")
        yield Static("", id="card-path", classes="text-meta")
        yield Static("", id="card-meta", classes="text-body")
        yield Static("", id="card-providers", classes="text-meta")

    def on_mount(self) -> None:
        self.update_card()

    def update_card(self) -> None:
        project = self.app.project
        if project is None:
            return
        mode = self.app.current_mode()
        self.query_one("#card-name", Static).update(project.name)
        self.query_one("#card-path", Static).update(project.path)
        self.query_one("#card-meta", Static).update(f"{project.branch} · {mode.name if mode else 'nessuna modalità'}")
        self.query_one("#card-providers", Static).update(" · ".join(PROVIDER_LABELS[item] for item in project.providers))


class ProjectOverlay(Horizontal):
    def compose(self) -> ComposeResult:
        yield ProjectCard()


class WizardScreen(Screen):
    STEP = 1
    STEP_TITLE = ""
    SHOWS_PROJECT = True
    BINDINGS = [("escape", "back", "Indietro")]

    def compose(self) -> ComposeResult:
        yield Static(f"Passo {self.STEP} di {TOTAL_STEPS} · {self.STEP_TITLE}", classes="text-meta wizard-step")
        if self.SHOWS_PROJECT and self.app.project is not None:
            yield ProjectOverlay()
        yield from self.body()
        yield Footer()

    def body(self) -> ComposeResult:
        raise NotImplementedError

    def refresh_catalog(self) -> None:
        """Called by the app after the catalog is rescanned."""

    def action_back(self) -> None:
        if len(self.app.screen_stack) > 2:
            self.app.pop_screen()


class WelcomeScreen(WizardScreen):
    STEP = 1
    STEP_TITLE = "Inizio"
    SHOWS_PROJECT = False

    def body(self) -> ComposeResult:
        with Vertical(id="main", classes="panel narrow"):
            yield Static("Come vuoi iniziare?", classes="text-title")
            yield Button("Crea nuovo repository locale", id="start-create")
            yield Button("Clona repository", id="start-clone")
            yield Button("Carica progetto", id="start-load", variant="primary")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        kinds = {"start-create": "create", "start-clone": "clone", "start-load": "load"}
        self.app.project = None
        self.app.push_screen(SourceScreen(kinds[event.button.id or ""]))


class SourceScreen(WizardScreen):
    STEP = 2
    STEP_TITLE = "Progetto"
    SHOWS_PROJECT = False

    def __init__(self, kind: str) -> None:
        super().__init__()
        self.kind = kind
        self.STEP_TITLE = SOURCE_FIELDS[kind][0]

    def body(self) -> ComposeResult:
        title, action, fields = SOURCE_FIELDS[self.kind]
        with Vertical(id="main", classes="panel"):
            yield Static(title, classes="text-heading")
            for key, label, placeholder in fields:
                yield Static(label, classes="text-meta")
                yield Input(placeholder=placeholder, id=f"field-{key}")
                if key in FOLDER_FIELDS:
                    yield Button("Scegli cartella in Esplora file", id=f"browse-{key}")
            yield Button(action, id="submit", variant="primary")
            yield Button("Indietro", id="back")

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id == "back":
            self.app.pop_screen()
        elif button_id.startswith("browse-"):
            await self._browse(button_id.removeprefix("browse-"))
        elif button_id == "submit":
            await self._submit()

    async def _browse(self, key: str) -> None:
        if sys.platform != "win32":
            self.app.notify("Esplora file è disponibile solo su Windows.", severity="warning")
            return
        field = self.query_one(f"#field-{key}", Input)
        chosen = await asyncio.to_thread(pick_folder, field.value.strip(), key in NEW_FOLDER_FIELDS)
        if chosen:
            field.value = chosen

    async def _submit(self) -> None:
        fields = SOURCE_FIELDS[self.kind][2]
        values = {key: self.query_one(f"#field-{key}", Input).value.strip() for key, _label, _hint in fields}
        if not all(values.values()):
            self.app.notify("Compila tutti i campi.", severity="warning")
            return
        try:
            state = await asyncio.to_thread(self._open, values)
            self.app.open_project(state)
        except ENGINE_ERRORS as exc:
            self.app.notify(str(exc), severity="error")
            return
        self.app.push_screen(ProviderScreen(tuple(state.providers)))

    def _open(self, values: dict[str, str]) -> ProjectState:
        if self.kind == "load":
            return adopt_project(values["path"])
        if self.kind == "clone":
            return clone_project(values["url"], values["dest"])
        return create_project(values["parent"], values["name"])


class ProviderScreen(WizardScreen):
    STEP = 3
    STEP_TITLE = "Compatibilità"
    SHOWS_PROJECT = False

    def __init__(self, providers: tuple[str, ...]) -> None:
        super().__init__()
        self.selected = set(providers)

    def body(self) -> ComposeResult:
        with Horizontal(id="provider-layout"):
            with Vertical(id="provider-center"):
                with Vertical(id="main", classes="panel"):
                    yield Static("Quali provider vuoi utilizzare?", classes="text-heading")
                    yield Static("Puoi attivarne più di uno per lo stesso progetto.", classes="text-meta")
                    with Horizontal(id="provider-tiles"):
                        for provider in PROVIDER_FOLDERS:
                            yield Button(self._label(provider), id=f"provider-{provider}",
                                         variant="primary" if provider in self.selected else "default")
                    yield Button("Continua", id="continue", variant="primary", disabled=not self.selected)
                    yield Button("Indietro", id="back")
            with Vertical(id="provider-sidebar"):
                yield ProjectCard()
                with Vertical(id="provider-targets"):
                    yield Static("Destinazioni", classes="text-heading")
                    yield Static(self._destinations(), id="provider-destinations", classes="text-meta")

    def on_mount(self) -> None:
        self._show_selected()

    def _show_selected(self) -> None:
        labels = [PROVIDER_LABELS[provider] for provider in PROVIDER_FOLDERS if provider in self.selected]
        self.query_one("#card-providers", Static).update(" · ".join(labels) or "Nessun provider")
        self.query_one("#provider-destinations", Static).update(self._destinations())
        self.query_one("#continue", Button).disabled = not self.selected

    def _label(self, provider: str) -> str:
        status = "Attivo" if provider in self.selected else "Inattivo"
        return f"{PROVIDER_LABELS[provider]}\n{PROVIDER_FOLDERS[provider]}/\n{status}"

    def _destinations(self) -> str:
        lines = []
        for provider in PROVIDER_FOLDERS:
            if provider in self.selected:
                root = PROVIDER_FOLDERS[provider]
                instructions = "rules" if provider == "claude" else "instructions"
                lines.append(f"{root}/ → skills/, {instructions}/, agents/")
                if provider == "standard":
                    lines.append("MCP e plugin → .codex/config.toml, .agents/plugins/")
                else:
                    lines.append("MCP → .mcp.json · plugin → .claude/skills/")
        return "\n".join(lines) or "Seleziona almeno un provider."

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id.startswith("provider-"):
            provider = button_id.removeprefix("provider-")
            self.selected.symmetric_difference_update({provider})
            event.button.label = self._label(provider)
            event.button.variant = "primary" if provider in self.selected else "default"
            self._show_selected()
        elif button_id == "back":
            self.app.pop_screen()
        elif button_id == "continue" and self.selected and self.app.project is not None:
            try:
                state = set_providers(self.app.project.path, list(self.selected))
            except ENGINE_ERRORS as exc:
                self.app.notify(str(exc), severity="error")
                return
            self.app.project.providers = tuple(state.providers)
            self.query_one(ProjectCard).update_card()
            self.app.push_screen(ProfileScreen())


class ProfileScreen(WizardScreen):
    STEP = 4
    STEP_TITLE = "Profilo"

    def body(self) -> ComposeResult:
        mode = self.app.current_mode()
        with Vertical(id="main", classes="panel"):
            yield Static("Profilo di lavoro", classes="text-heading")
            yield Select(
                self._options(),
                value=mode.id if mode else Select.BLANK,
                allow_blank=mode is None,
                id="mode-select",
            )
            yield Static("", id="mode-description", classes="text-body")
            yield Static("", id="package-summary", classes="text-meta")
            yield Static("", id="package-warnings", classes="text-warning")
            yield Button("Modifica pacchetto", id="edit-package")
            yield Button("Continua", id="continue", variant="primary")
            yield Button("Indietro", id="back")

    def on_mount(self) -> None:
        self.refresh_catalog()

    def _options(self) -> list[tuple[str, str]]:
        return [(mode.name, mode.id) for mode in self.app.catalog.modes]

    def refresh_catalog(self) -> None:
        mode = self.app.current_mode()
        select = self.query_one("#mode-select", Select)
        select.set_options(self._options())
        if mode is not None:
            select.value = mode.id
        self._show_mode(mode)

    def _show_mode(self, mode: Mode | None) -> None:
        catalog = self.app.catalog
        self.query_one("#mode-description", Static).update(
            mode.description if mode else "Nessuna modalità in catalog/modes/."
        )
        if mode is None:
            self.query_one("#package-summary", Static).update("")
            self.query_one("#package-warnings", Static).update("")
        else:
            keys = effective_keys(catalog, mode, self.app.overrides_for(mode))
            counts = Counter(section for section, _name in keys)
            summary = ", ".join(f"{count} {section}" for section, count in sorted(counts.items())) or "nessuna voce"
            warnings = [
                f"{r.section}/{r.written} {REFERENCE_REASONS[r.status]}"
                for r in mode_resolutions(catalog, mode)
                if r.status != "ok"
            ]
            self.query_one("#package-summary", Static).update(f"Pacchetto: {summary}")
            self.query_one("#package-warnings", Static).update("\n".join(warnings))
        self.query_one("#continue", Button).disabled = mode is None
        self.query_one("#edit-package", Button).disabled = mode is None
        for card in self.query(ProjectCard):
            card.update_card()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.value is Select.BLANK:
            return
        if not self.app.select_mode(str(event.value)):
            self.refresh_catalog()
            return
        self._show_mode(self.app.current_mode())

    def on_button_pressed(self, event: Button.Pressed) -> None:
        mode = self.app.current_mode()
        if event.button.id == "back":
            self.app.pop_screen()
        elif event.button.id == "continue" and mode is not None:
            self.app.push_screen(ReviewScreen())
        elif event.button.id == "edit-package" and mode is not None and self.app.project is not None:
            package = PackageScreen(
                self.app.catalog,
                mode,
                self.app.overrides_for(mode),
                self.app.project.name,
            )
            self.app.push_screen(package, self._package_saved)

    def _package_saved(self, choice: PackageChoice | None) -> None:
        mode = self.app.current_mode()
        if choice is None or mode is None or self.app.project is None:
            return
        if choice.scope == "project":
            self._save_for_project(mode, choice.overrides)
        else:
            self._save_to_catalog(mode, choice.overrides)

    def _save_for_project(self, mode: Mode, overrides: dict[Key, bool]) -> None:
        try:
            save_project_overrides(self.app.project.path, mode.id, overrides)
        except ENGINE_ERRORS as exc:
            self.app.notify(f"Salvataggio non riuscito: {exc}", severity="error")
            return
        self.refresh_catalog()

    def _save_to_catalog(self, mode: Mode, overrides: dict[Key, bool]) -> None:
        catalog = self.app.catalog
        included = effective_keys(catalog, mode, overrides)
        try:
            save_mode(catalog.root, mode, package_references(catalog, mode, included))
        except OSError as exc:
            self.app.notify(f"Salvataggio non riuscito: {exc}", severity="error")
            return
        self.app.reload_catalog()
        try:
            save_project_overrides(self.app.project.path, mode.id, {})
        except ENGINE_ERRORS as exc:
            self.app.notify(f"Pacchetto salvato, ma le modifiche del progetto non sono state pulite: {exc}", severity="error")
        self.app.notify(f"Pacchetto {mode.name} aggiornato nel catalogo.")
        self.refresh_catalog()


class PackageScreen(ModalScreen[PackageChoice | None]):
    DEFAULT_CSS = """
    PackageScreen {
        align: center middle;
        background: $background 80%;
    }
    #package-box {
        width: 84;
        height: 90%;
        padding: $space-sm $space-md;
        background: $surface;
        border: round $border;
        overflow-y: auto;
    }
    #package-list {
        height: 1fr;
        min-height: 5;
    }
    .pkg-row {
        height: auto;
        margin-bottom: $space-xs;
    }
    .pkg-row Vertical {
        width: 1fr;
        height: auto;
    }
    .pkg-row Switch {
        width: auto;
    }
    #package-box Button {
        width: 100%;
        margin-bottom: $space-xs;
    }
    """
    BINDINGS = [("escape", "cancel", "Annulla")]

    def __init__(self, catalog: Catalog, mode: Mode, overrides: dict[Key, bool], project_name: str) -> None:
        super().__init__()
        self._catalog = catalog
        self._mode = mode
        self._project_name = project_name
        self._defaults = default_keys(catalog, mode)
        self._overrides = dict(overrides)
        self._included = effective_keys(catalog, mode, overrides)
        self._switches: dict[Switch, Key] = {}
        self._rows: dict[Key, tuple[Entry, Static]] = {}

    def compose(self) -> ComposeResult:
        with Vertical(id="package-box"):
            yield Static(f"Pacchetto {self._mode.name}", classes="text-heading")
            yield Static(
                f"Salva nel pacchetto modifica il file del catalogo per tutti i progetti. "
                f"Salva solo per {self._project_name} vale solo per questo progetto.",
                classes="text-meta",
            )
            with VerticalScroll(id="package-list"):
                for section, entries in self._catalog.sections.items():
                    yield Static(section, classes="text-heading")
                    for entry in entries:
                        yield self._row(entry)
                missing = [r for r in mode_resolutions(self._catalog, self._mode) if r.status != "ok"]
                if missing:
                    yield Static("Riferimenti non trovati", classes="text-heading")
                    for reference in missing:
                        yield Static(
                            f"{reference.section}/{reference.written} {REFERENCE_REASONS[reference.status]}",
                            classes="text-warning",
                        )
            yield Button("Ripristina default", id="reset")
            yield Button(f"Salva nel pacchetto {self._mode.name}", id="save-catalog", variant="primary")
            yield Button(f"Salva solo per {self._project_name}", id="save-project")
            yield Button("Annulla", id="cancel")
        yield Footer()

    def _row(self, entry: Entry) -> Horizontal:
        key = (entry.section, entry.name)
        switch = Switch(value=key in self._included)
        meta = Static(self._meta_text(key, entry), classes="text-meta")
        self._switches[switch] = key
        self._rows[key] = (entry, meta)
        return Horizontal(Vertical(Static(entry.name, classes="text-body"), meta), switch, classes="pkg-row")

    def _meta_text(self, key: Key, entry: Entry) -> str:
        kind = "cartella · junction" if entry.is_dir else "file · hard link"
        state = "modificato" if key in self._overrides else "default"
        return f"{kind} · {state}"

    def on_switch_changed(self, event: Switch.Changed) -> None:
        key = self._switches.get(event.switch)
        if key is None:
            return
        set_override(self._overrides, key, event.value, key in self._defaults)
        if event.value:
            self._included.add(key)
        else:
            self._included.discard(key)
        entry, meta = self._rows[key]
        meta.update(self._meta_text(key, entry))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save-catalog":
            self.dismiss(PackageChoice("catalog", dict(self._overrides)))
        elif event.button.id == "save-project":
            self.dismiss(PackageChoice("project", dict(self._overrides)))
        elif event.button.id == "cancel":
            self.dismiss(None)
        elif event.button.id == "reset":
            self._overrides.clear()
            for switch, key in self._switches.items():
                switch.value = key in self._defaults

    def action_cancel(self) -> None:
        self.dismiss(None)


class ReviewScreen(WizardScreen):
    STEP = 5
    STEP_TITLE = "Anteprima"
    SHOWS_PROJECT = False

    def body(self) -> ComposeResult:
        mode = self.app.current_mode()
        project = self.app.project
        changes: list[PlannedChange] = []
        rows: list[Text] = []
        error: str | None = None
        if mode is None or project is None:
            error = "Nessuna modalità selezionata."
        else:
            try:
                plan, links = self._plan()
                changes = [change for change in plan if change.action != "unchanged"]
                rows = [self._change_text(change, links) for change in changes]
            except ENGINE_ERRORS as exc:
                error = str(exc)
        has_conflicts = any(change.action == "conflict" for change in changes)
        with Horizontal(id="review-layout"):
            with Vertical(id="review-center"):
                with Vertical(id="main", classes="panel"):
                    yield Button(
                        "Applica", id="apply", variant="primary",
                        disabled=error is not None or not changes or has_conflicts,
                    )
                    yield Button("Indietro", id="back")
                    if has_conflicts:
                        yield Button("Clean", id="clean", variant="warning")
                        yield Static(
                            "Clean rimuove tutti i collegamenti gestiti e aggiorna l'anteprima.",
                            classes="text-meta",
                        )
            with Vertical(id="review-sidebar"):
                if project is not None:
                    yield ProjectCard()
                with Vertical(id="review-diff"):
                    yield Static("Diff anteprima", classes="text-heading")
                    with VerticalScroll(id="review-diff-scroll"):
                        if error is not None:
                            yield Static(error, classes="text-warning")
                        elif not changes:
                            yield Static("Nessuna modifica prevista", classes="text-body")
                        for row in rows:
                            yield Static(row, classes="change-row")

    def _plan(self) -> tuple[list[PlannedChange], dict[str, Path]]:
        project = self.app.project
        state = adopt_project(project.path)
        links = desired_links(state, self.app.catalog)
        return plan_project(project.path), links

    @staticmethod
    def _change_text(change: PlannedChange, links: dict[str, Path]) -> Text:
        colour = ACTION_COLOURS.get(change.action, COLORS["foreground"])
        source = links.get(change.path)
        if source is None:
            return Text.assemble(
                (f"{change.action:<11}", colour),
                (f"{change.path}  {change.detail}", COLORS["foreground"]),
            )
        link = "junction" if source.is_dir() else "hard link"
        target = change.path + ("/" if source.is_dir() else "")
        detail = f"\n{'':<11}← catalog/{source.parent.name}/{source.name}"
        if change.action == "conflict":
            detail += f"  {change.detail}"
        return Text.assemble(
            (f"{change.action:<11}", colour),
            (f"{link} {target}", COLORS["foreground"]),
            (detail, COLORS["muted"]),
        )

    def refresh_catalog(self) -> None:
        self.refresh(recompose=True)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "apply":
            self._apply()
        elif event.button.id == "clean":
            self._clean()
        elif event.button.id == "back":
            self.app.pop_screen()

    def _clean(self) -> None:
        project = self.app.project
        if project is None:
            return
        try:
            clean_project(project.path)
        except ENGINE_ERRORS as exc:
            self.app.notify(str(exc), severity="error")
            return
        self.app.notify("Clean completato. Anteprima aggiornata.")
        self.refresh(recompose=True)

    def _apply(self) -> None:
        project = self.app.project
        if project is None:
            return
        try:
            plan = plan_project(project.path)
            result = apply_project(project.path, expected_plan=tuple(item.display() for item in plan))
        except ENGINE_ERRORS as exc:
            self.app.notify(str(exc), severity="error")
            return
        self.app.notify("Collegamenti applicati: " + (", ".join(result.changed) or "nessuno"))
        self._return_to_start()

    def _return_to_start(self) -> None:
        while len(self.app.screen_stack) > 2 and not isinstance(self.app.screen, WelcomeScreen):
            self.app.pop_screen()


SCREENS_CSS = """
Screen {
    layers: base overlay;
}

WizardScreen {
    align: center middle;
    background: $background;
}

.wizard-step {
    dock: top;
    height: 1;
    padding: 0 $space-md;
}

ProjectOverlay {
    layer: overlay;
    dock: right;
    width: 44;
    height: auto;
    offset-y: 1;
    padding: 0 $space-sm;
}

#review-layout, #provider-layout {
    width: 100%;
    height: 1fr;
}

#provider-tiles {
    height: 7;
}

#provider-tiles > Button {
    width: 1fr;
    height: 100%;
    margin: 0 1;
}

#review-center, #provider-center {
    width: 1fr;
    height: 100%;
    align: center middle;
}

#review-center > .panel, #provider-center > .panel {
    max-width: 100%;
}

#review-sidebar, #provider-sidebar {
    width: 40%;
    height: 100%;
    padding: $space-xs $space-sm;
}

#review-sidebar > ProjectCard, #provider-sidebar > ProjectCard {
    width: 100%;
    margin-bottom: $space-xs;
}

#provider-targets {
    width: 100%;
    height: auto;
    background: $panel;
    border: round $border;
    padding: $space-xs $space-sm;
}

#review-diff {
    width: 100%;
    height: 1fr;
    background: $panel;
    border: round $border;
    padding: $space-xs $space-sm;
}

#review-diff-scroll {
    width: 100%;
    height: 1fr;
}

.panel {
    width: 60;
    height: auto;
    max-height: 100%;
    padding: $space-sm $space-md;
    overflow-y: auto;
}

.panel.narrow {
    width: 40;
}

.panel > * {
    width: 100%;
    margin-bottom: $space-xs;
}
"""
