import importlib.util
import sys
from pathlib import Path

from conftest import MODULE_PATH, load_app

MW = load_app()


def test_resolve_log_file_on_frozen_macos_uses_writable_user_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(MW.sys, "frozen", True, raising=False)
    monkeypatch.setattr(MW.sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))

    log = Path(MW.resolve_log_file())

    assert log == tmp_path / "Library" / "Application Support" / "MathWizard" / "mathwizard.log"
    assert log.exists()


def test_install_exception_logging_logs_traceback_and_keeps_default_hook(tmp_path, monkeypatch):
    import threading

    log = tmp_path / "startup.log"
    monkeypatch.setattr(MW, "LOG_FILE", str(log))
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    seen = []
    monkeypatch.setattr(MW.sys, "excepthook", lambda *args: seen.append(args))

    MW.install_exception_logging()
    try:
        raise RuntimeError("boot boom")
    except RuntimeError:
        exc_type, exc_value, exc_tb = sys.exc_info()
        MW.sys.excepthook(exc_type, exc_value, exc_tb)

    content = log.read_text(encoding="utf-8")
    assert "RuntimeError: boot boom" in content
    assert "Eccezione non gestita" in content
    assert len(seen) == 1

    MW.sys.excepthook(SystemExit, SystemExit(0), None)
    assert content == log.read_text(encoding="utf-8")
    assert len(seen) == 2


def test_resolve_log_files_on_frozen_macos_uses_multiple_writable_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(MW.sys, "frozen", True, raising=False)
    monkeypatch.setattr(MW.sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))

    logs = [Path(p) for p in MW.resolve_log_files()]

    assert tmp_path / "Library" / "Application Support" / "MathWizard" / "mathwizard.log" in logs
    assert tmp_path / "Library" / "Logs" / "MathWizard" / "mathwizard.log" in logs
    assert all(p.exists() for p in logs)


def test_log_critical_writes_all_paths(tmp_path, monkeypatch):
    paths = [str(tmp_path / "a.log"), str(tmp_path / "b.log")]
    monkeypatch.setattr(MW, "LOG_FILES", paths)
    monkeypatch.setattr(MW, "LOG_FILE", paths[0])

    MW.log_critical("crash di prova")

    for p in paths:
        assert "crash di prova" in Path(p).read_text(encoding="utf-8")


def test_runtime_hook_logs_startup(tmp_path, monkeypatch):
    hook_path = MODULE_PATH.parent / "runtime_log_hook.py"
    hook_spec = importlib.util.spec_from_file_location("mw_runtime_hook", hook_path)
    hook = importlib.util.module_from_spec(hook_spec)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "MathWizard"))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    import threading

    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    hook_spec.loader.exec_module(hook)

    assert len(hook.LOG_FILES) >= 2
    for path in hook.LOG_FILES:
        assert "Avvio bundle Math Wizard" in Path(path).read_text(encoding="utf-8")
