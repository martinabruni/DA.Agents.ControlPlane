from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Footer, Header, Input, Select, Static

from .catalog import load_catalog, list_skills
from .engine import (
    ControlPlaneError,
    ProjectState,
    adopt_project,
    apply_project,
    clean_project,
    clone_project,
    configure_project,
    plan_project,
    status_project,
)


class ConfirmClean(ModalScreen[bool]):
    CSS = """
    ConfirmClean {
        align: center middle;
        background: $background 80%;
    }

    #confirm-box {
        width: 58;
        height: auto;
        padding: 1 2;
        border: heavy #c49a55;
        background: #173640;
    }

    #confirm-actions {
        height: 3;
        margin-top: 1;
        align-horizontal: right;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-box"):
            yield Static("Remove only verified control-plane files and junctions?", id="confirm-copy")
            with Horizontal(id="confirm-actions"):
                yield Button("Keep files", id="cancel-clean")
                yield Button("Clean project", variant="error", id="confirm-clean")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "confirm-clean")


class ControlPlaneApp(App[None]):
    TITLE = "DA Agents Control Plane"
    SUB_TITLE = "Local project configuration"
    BINDINGS = [
        ("ctrl+p", "preview", "Preview"),
        ("ctrl+s", "apply", "Apply preview"),
        ("ctrl+q", "quit", "Quit"),
    ]
    CSS = """
    Screen {
        background: #173640;
        color: #e5e5d9;
    }

    Header {
        background: #173640;
        color: #e5e5d9;
    }

    Footer {
        background: #102a32;
        color: #e5e5d9;
    }

    #masthead {
        height: 3;
        padding: 1 2;
        border-bottom: solid #c49a55;
        color: #e5e5d9;
    }

    #workspace {
        height: 1fr;
    }

    #controls {
        width: 46;
        min-width: 38;
        padding: 1 2;
        border-right: solid #536a70;
        overflow-y: auto;
    }

    #register {
        width: 1fr;
        padding: 1 2;
    }

    .field-label {
        margin-top: 1;
        color: #c49a55;
    }

    Input, Select {
        margin-top: 1;
        border: tall #536a70;
        background: #102a32;
    }

    Checkbox {
        margin-top: 1;
    }

    #selection-help {
        color: #aeb9b5;
        height: 3;
    }

    #actions {
        height: auto;
        margin-top: 1;
    }

    #actions Button {
        margin-right: 1;
    }

    #plan-view, #status-view {
        height: 1fr;
        border-top: solid #536a70;
        padding: 1 0;
        overflow-y: auto;
    }

    #plan-heading {
        color: #c49a55;
        padding-bottom: 1;
    }

    Button:focus, Input:focus, Select:focus, Checkbox:focus {
        border: tall #c49a55;
    }

    .warning {
        color: #b76555;
    }

    @media (max-width: 90) {
        #controls {
            width: 39;
            min-width: 32;
        }
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self._last_plan: tuple[str, ...] | None = None
        catalog = load_catalog()
        modes = catalog["modes"]
        self._mode_options = [(item.name, item.id) for item in sorted(modes.values(), key=lambda item: item.id)]
        self._catalog_ids = {
            "skills": list_skills(),
            "instructions": sorted(catalog["instructions"]),
            "agents": sorted(catalog["agents"]),
        }

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("DA / Control Plane     Preview local changes before they touch a repository.", id="masthead")
        with Horizontal(id="workspace"):
            with Vertical(id="controls"):
                yield Static("Project", classes="field-label")
                yield Input(placeholder=r"C:\path\to\git\repository", id="project-path")
                yield Button("Adopt / load project", id="adopt", variant="primary")
                yield Static("Or clone a repository", classes="field-label")
                yield Input(placeholder="https://host/org/repository.git", id="clone-url")
                yield Input(placeholder=r"C:\work\new-repository", id="clone-destination")
                yield Button("Clone + adopt", id="clone")
                yield Static("Working mode", classes="field-label")
                yield Select(self._mode_options, value="mvp", allow_blank=False, id="mode")
                yield Static("Stack modules (comma-separated)", classes="field-label")
                yield Input(placeholder="python, dotnet, typescript", id="stacks")
                yield Static("Target clients", classes="field-label")
                yield Checkbox("GitHub Copilot", value=True, id="client-copilot")
                yield Checkbox("Claude", id="client-claude")
                yield Checkbox("Cursor", id="client-cursor")
                yield Static("Explicit selections (category:id)", classes="field-label")
                yield Input(placeholder="skills:slug, instructions:quality, agents:reviewer", id="include")
                yield Input(placeholder="skills:slug, instructions:quality, agents:reviewer", id="exclude")
                yield Static(
                    "First field includes; second excludes. Agent files target Copilot and Claude.",
                    id="selection-help",
                )
                yield Static(
                    "Available IDs - "
                    + "; ".join(
                        f"{kind}: {', '.join(items) or 'none'}"
                        for kind, items in self._catalog_ids.items()
                    ),
                    id="catalog-help",
                )
                with Horizontal(id="actions"):
                    yield Button("Preview", id="preview", variant="primary")
                    yield Button("Apply preview", id="apply", disabled=True)
                    yield Button("Clean", id="clean", variant="error")
            with Vertical(id="register"):
                yield Static("Change register", id="plan-heading")
                yield Static("Adopt a Git repository to see a concrete plan here.", id="plan-view", markup=False)
                yield Static("", id="status-view", markup=False)
        yield Footer()

    def on_input_changed(self, event: Input.Changed) -> None:
        self._invalidate_preview()

    def on_select_changed(self, event: Select.Changed) -> None:
        self._invalidate_preview()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        self._invalidate_preview()

    def _invalidate_preview(self) -> None:
        self._last_plan = None
        self.query_one("#apply", Button).disabled = True

    def _selection_values(self, field_id: str) -> list[str]:
        value = self.query_one(f"#{field_id}", Input).value
        return [part.strip() for part in value.split(",") if part.strip()]

    def _profile_values(self) -> dict[str, object]:
        clients = [
            client
            for client in ("copilot", "claude", "cursor")
            if self.query_one(f"#client-{client}", Checkbox).value
        ]
        return {
            "mode": str(self.query_one("#mode", Select).value),
            "stacks": self._selection_values("stacks"),
            "clients": clients,
            "include": self._selection_values("include"),
            "exclude": self._selection_values("exclude"),
        }

    def _set_message(self, message: str, *, warning: bool = False) -> None:
        view = self.query_one("#plan-view", Static)
        view.remove_class("warning")
        if warning:
            view.add_class("warning")
        view.update(message)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "adopt":
            self._adopt()
        elif event.button.id == "clone":
            self._clone()
        elif event.button.id == "preview":
            self.action_preview()
        elif event.button.id == "apply":
            self.action_apply()
        elif event.button.id == "clean":
            self.push_screen(ConfirmClean(), self._clean_confirmed)

    def _adopt(self) -> None:
        path = self.query_one("#project-path", Input).value.strip()
        try:
            state = adopt_project(path)
            self._populate_profile(state)
            self._set_message(f"Loaded local profile for {state.repo_root}")
            self._refresh_status()
            self._invalidate_preview()
        except (ControlPlaneError, OSError) as exc:
            self._set_message(str(exc), warning=True)

    def _clone(self) -> None:
        url = self.query_one("#clone-url", Input).value.strip()
        destination = self.query_one("#clone-destination", Input).value.strip()
        if not url or not destination:
            self._set_message("Enter both a Git URL and a new destination path.", warning=True)
            return
        try:
            state = clone_project(url, destination)
            self._populate_profile(state)
            self.query_one("#clone-url", Input).value = ""
            self._set_message(f"Cloned and adopted {state.repo_root}")
            self._refresh_status()
            self._invalidate_preview()
        except (ControlPlaneError, OSError) as exc:
            self._set_message(str(exc), warning=True)

    def _populate_profile(self, state: ProjectState) -> None:
        self.query_one("#project-path", Input).value = state.repo_root
        self.query_one("#mode", Select).value = state.mode
        self.query_one("#stacks", Input).value = ", ".join(state.stacks)
        for client in ("copilot", "claude", "cursor"):
            self.query_one(f"#client-{client}", Checkbox).value = client in state.clients
        self.query_one("#include", Input).value = self._format_selections(state.include)
        self.query_one("#exclude", Input).value = self._format_selections(state.exclude)

    @staticmethod
    def _format_selections(values: dict[str, list[str]]) -> str:
        return ", ".join(f"{kind}:{item}" for kind, items in values.items() for item in items)

    def action_preview(self) -> None:
        path = self.query_one("#project-path", Input).value.strip()
        if not path:
            self._set_message("Enter a repository path, then adopt it.", warning=True)
            return
        try:
            profile = self._profile_values()
            configure_project(path, **profile)
            plan = plan_project(path)
            has_changes = any(item.action != "unchanged" for item in plan)
            self._last_plan = tuple(item.display() for item in plan) if has_changes else None
            self._set_message(
                "\n".join(item.display() for item in plan)
                if has_changes
                else "No changes planned; outputs are already correct."
            )
            self.query_one("#apply", Button).disabled = not has_changes
            self._refresh_status()
        except (ControlPlaneError, OSError) as exc:
            self._last_plan = None
            self.query_one("#apply", Button).disabled = True
            self._set_message(str(exc), warning=True)

    def action_apply(self) -> None:
        if self._last_plan is None:
            self._set_message("Preview the current selections before applying them.", warning=True)
            return
        path = self.query_one("#project-path", Input).value.strip()
        try:
            current = tuple(item.display() for item in plan_project(path))
            if current != self._last_plan:
                self._invalidate_preview()
                self._set_message("The plan changed since preview. Review the new plan before applying.", warning=True)
                return
            result = apply_project(path, expected_plan=self._last_plan)
            self._last_plan = None
            self.query_one("#apply", Button).disabled = True
            summary = "Applied. Changed: " + (", ".join(result.changed) or "none")
            if result.unchanged:
                summary += "\nAlready correct: " + ", ".join(result.unchanged)
            self._set_message(summary)
            self._refresh_status()
        except (ControlPlaneError, OSError) as exc:
            self._set_message(str(exc), warning=True)

    def _clean_confirmed(self, confirmed: bool | None) -> None:
        if not confirmed:
            return
        path = self.query_one("#project-path", Input).value.strip()
        try:
            removed = clean_project(path)
            self._invalidate_preview()
            self._set_message("Removed: " + (", ".join(removed) or "none"))
            self._refresh_status()
        except (ControlPlaneError, OSError) as exc:
            self._set_message(str(exc), warning=True)

    def _refresh_status(self) -> None:
        path = self.query_one("#project-path", Input).value.strip()
        if not path:
            self.query_one("#status-view", Static).update("")
            return
        try:
            self.query_one("#status-view", Static).update("\n".join(status_project(path)))
        except (ControlPlaneError, OSError) as exc:
            self.query_one("#status-view", Static).update(str(exc))


def run() -> None:
    ControlPlaneApp().run()
