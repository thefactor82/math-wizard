"""Verifica del secondo batch: percorsi condivisi e Resource Manager in engine/resources."""

from __future__ import annotations

import json

from conftest import REPO_ROOT, load_app
from engine import resources as engine_resources
from engine.resources import manager as engine_manager
from engine.resources import paths as engine_paths
import resource_manager

MW = load_app()


def test_facciata_e_engine_condividono_le_stesse_classi():
    assert engine_resources.ResourceManager is engine_manager.ResourceManager
    assert engine_resources.ResourceManager is resource_manager.ResourceManager
    assert engine_resources.ResourceManager is MW.ResourceManager
    assert engine_resources.development_key_provider is resource_manager.development_key_provider
    assert engine_resources.env_key_provider is resource_manager.env_key_provider
    assert engine_resources.ResourceNotFoundError is resource_manager.ResourceNotFoundError


def test_radice_sorgente_e_wrapper_dei_percorsi():
    assert engine_paths.SOURCE_ROOT == str(REPO_ROOT)
    assert engine_resources.SOURCE_ROOT == MW.SOURCE_ROOT
    assert MW.resource_path("data/levels.json") == engine_paths.resource_path("data/levels.json")
    assert MW.app_base_dir() == engine_paths.app_base_dir()
    assert MW.data_path("mathwizard.log") == engine_paths.data_path("mathwizard.log")
    assert MW.resources.base_dir == REPO_ROOT


def test_resource_path_usa_meipass_quando_presente(tmp_path, monkeypatch):
    import os

    monkeypatch.setattr(MW.sys, "_MEIPASS", str(tmp_path), raising=False)
    expected = os.path.join(str(tmp_path), "fonts", "DynaPuff.ttf")
    assert os.path.normpath(MW.resource_path("fonts/DynaPuff.ttf")) == expected
    assert os.path.normpath(engine_paths.resource_path("fonts/DynaPuff.ttf")) == expected


def test_app_base_dir_bundle_macos_identico_tra_wrapper_e_engine(tmp_path, monkeypatch):
    exe = tmp_path / "MathWizard.app" / "Contents" / "MacOS" / "MathWizard"
    exe.parent.mkdir(parents=True)
    monkeypatch.setattr(MW.sys, "frozen", True, raising=False)
    monkeypatch.setattr(MW.sys, "platform", "darwin")
    monkeypatch.setattr(MW.sys, "executable", str(exe))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert MW.app_base_dir() == engine_paths.app_base_dir() == str(tmp_path)
    assert MW.data_path("mathwizard.log") == str(tmp_path / "mathwizard.log")
    logs = MW.resolve_log_files()
    assert logs[0] == str(tmp_path / "Library" / "Application Support" / "MathWizard" / "mathwizard.log")
    assert str(tmp_path / "mathwizard.log") in logs
    assert (tmp_path / "mathwizard.log").is_file()
    assert (tmp_path / "Library" / "Application Support" / "MathWizard" / "mathwizard.log").is_file()


def test_monkeypatch_di_app_base_dir_resta_efficace(tmp_path, monkeypatch):
    monkeypatch.setattr(MW, "app_base_dir", lambda: str(tmp_path))
    assert MW.data_path("dati.json") == str(tmp_path / "dati.json")
    assert MW.resolve_log_files()[0] == str(tmp_path / "mathwizard.log")


def test_manager_del_motore_carica_risorse_reali_in_chiaro():
    rm = engine_resources.ResourceManager(base_dir=MW.SOURCE_ROOT)
    try:
        assert rm.base_dir == REPO_ROOT
        assert rm.exists("data/levels.json")
        assert isinstance(rm.json("data/levels.json"), dict)
        assert rm.image("graphics/misc/icon.png", convert=False).get_size()[0] > 0
        assert rm.stats["file_reads"] > 0
    finally:
        rm.close()

    default = engine_manager.ResourceManager()
    try:
        assert default.base_dir == REPO_ROOT
        assert default.exists("fonts/DynaPuff.ttf")
    finally:
        default.close()
