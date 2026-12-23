"""Textual application for the control plane: catalog, project state and wizard screens."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, RichLog, Static

from ..catalog import CATALOG_DIRECTORY, Catalog, CatalogError, Key, Mode, scan_catalog
from ..engine import ControlPlaneError, ProjectState, get_project_overrides, set_mode
from ..skill_updates import update_skills
from .screens import SCREENS_CSS, ProjectInfo, WelcomeScreen, WizardScreen
from .tokens import BASE_CSS, THEME


def _current_branch(path: str) -> str:
    result = subprocess.run(
        ["git", "-C", path, "branch", "--show-current"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return result.stdout.strip() or "-"


class ControlPlaneApp(App[bool]):
    TITLE = "DA Agents Control Plane"
    SUB_TITLE = "Configurazione locale"
    CSS = BASE_CSS + SCREENS_CSS
    AUTO_FOCUS = ""
    BINDINGS = [
        Binding("ctrl+q", "quit", "Esci"),
        Binding("ctrl+r", "restart", "Riavvia"),
        Binding("ctrl+u", "update_skills", "Aggiorna skill"),
        Binding("r", "rescan", "Ricarica catalogo"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.register_theme(THEME)
        self.theme = THEME.name
        self.catalog = Catalog(CATALOG_DIRECTORY, {}, ())
        self.project: ProjectInfo | None = None
        self.mode_id: str | None = None

    def on_button_pressed(self, event: Button.Pressed) -> None:
        # Textual keeps focus on the pressed button, so its label stays highlighted when that screen is shown again.
        if event.button.is_attached:
            event.button.screen.set_focus(None)

    def on_mount(self) -> None:
        self.push_screen(WelcomeScreen())
        self.reload_catalog()

    def reload_catalog(self) -> bool:
        try:
            self.catalog = scan_catalog()
        except CatalogError as exc:
            self.notify(str(exc), severity="error", timeout=10)
            return False
        return True

    def current_mode(self) -> Mode | None:
        return next((mode for mode in self.catalog.modes if mode.id == self.mode_id), None)

    def open_project(self, state: ProjectState) -> None:
        """Make a repository the current project; its mode must exist in the catalog."""
        mode_ids = [mode.id for mode in self.catalog.modes]
        if mode_ids and state.mode not in mode_ids:
            state = set_mode(state.repo_root, mode_ids[0])
        self.project = ProjectInfo(
            name=Path(state.repo_root).name,
            path=state.repo_root,
            branch=_current_branch(state.repo_root),
            providers=tuple(state.providers),
        )
        self.mode_id = state.mode

    def select_mode(self, mode_id: str) -> bool:
        if self.project is None:
            return False
        try:
            set_mode(self.project.path, mode_id)
        except (ControlPlaneError, CatalogError, OSError) as exc:
            self.notify(str(exc), severity="error")
            return False
        self.mode_id = mode_id
        return True

    def overrides_for(self, mode: Mode) -> dict[Key, bool]:
        if self.project is None:
            return {}
        try:
            return get_project_overrides(self.project.path, mode.id)
        except ControlPlaneError as exc:
            self.notify(str(exc), severity="error")
            return {}

    def action_rescan(self) -> None:
        if not self.reload_catalog():
            return
        self.notify(f"Catalogo: {len(self.catalog.sections)} sezioni, {len(self.catalog.modes)} modalità.")
        if isinstance(self.screen, WizardScreen):
            self.screen.refresh_catalog()

    def action_restart(self) -> None:
        self.exit(True)

    def action_update_skills(self) -> None:
        self.push_screen(SkillUpdateScreen())


def run() -> bool:
    return bool(ControlPlaneApp().run())


class SkillUpdateScreen(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Annulla")]
    CSS = """
    SkillUpdateScreen { align: center middle; }
    #skill-update-dialog { width: 72; height: auto; padding: 1 2; background: $panel; border: round $border; }
    #skill-update-actions { height: auto; layout: horizontal; }
    #skill-update-actions Button { margin-right: 1; }
    #skill-update-log { height: 1fr; min-height: 8; border: round $border; padding: 0 1; }
    #skill-update-status { height: auto; margin-bottom: 1; }
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="skill-update-dialog"):
            yield Static("Aggiornamento skill del catalogo", classes="text-heading")
            yield Static("Scarica le versioni upstream di tutte le skill registrate. Le modifiche verranno applicate al catalogo condiviso.", classes="text-body")
            yield Static("In attesa di conferma", id="skill-update-status", classes="text-meta")
            yield RichLog(id="skill-update-log", highlight=True, markup=False, wrap=True)
            with Vertical(id="skill-update-actions"):
                yield Button("Aggiorna", id="confirm-update", variant="primary")
                yield Button("Annulla", id="cancel-update")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel-update":
            self.dismiss(False)
            return
        event.button.disabled = True
        self.query_one("#cancel-update", Button).disabled = True
        self.query_one("#skill-update-status", Static).update("Download in corso…")
        self.query_one("#skill-update-log", RichLog).write("Avvio aggiornamento delle skill registrate.")
        self.run_worker(self._update(), exclusive=True, name="update-catalog-skills")

    async def _update(self) -> None:
        try:
            names = await asyncio.to_thread(update_skills, [], on_output=self._write_output)
            self.app.reload_catalog()
            self.query_one("#skill-update-status", Static).update(f"Aggiornamento completato: {len(names)} skill.")
            self.query_one("#skill-update-log", RichLog).write("Aggiornamento completato.")
            self.query_one("#cancel-update", Button).disabled = False
            self.query_one("#cancel-update", Button).label = "Chiudi"
        except (ControlPlaneError, OSError) as exc:
            self.query_one("#skill-update-status", Static).update(f"Aggiornamento non riuscito: {exc}")
            self.query_one("#skill-update-log", RichLog).write(str(exc))
            self.query_one("#cancel-update", Button).disabled = False
            self.query_one("#cancel-update", Button).label = "Chiudi"

    def _write_output(self, line: str) -> None:
        self.app.call_from_thread(self.query_one("#skill-update-log", RichLog).write, line)

    def action_cancel(self) -> None:
        self.dismiss(False)
