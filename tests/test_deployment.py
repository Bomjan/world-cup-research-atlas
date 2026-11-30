"""Check hosting configuration without starting another network listener."""

from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_host_assigned_port_and_concurrency_are_used(monkeypatch):
    monkeypatch.setenv('PORT', '8097')
    monkeypatch.setenv('WEB_CONCURRENCY', '1')
    config = runpy.run_path(str(ROOT / 'gunicorn.conf.py'))
    assert config['bind'] == '0.0.0.0:8097'
    assert config['workers'] == 1
    assert config['preload_app'] is True
    assert config['accesslog'] == '-'


@pytest.mark.parametrize('port', ['0', '65536', 'not-a-port'])
def test_invalid_hosting_ports_fail_early(monkeypatch, port):
    monkeypatch.setenv('PORT', port)
    with pytest.raises(ValueError):
        runpy.run_path(str(ROOT / 'gunicorn.conf.py'))


def test_production_lock_satisfies_its_declared_dependencies():
    from importlib.metadata import distribution
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name
    lock = {
        canonicalize_name(name): version
        for line in (ROOT / 'requirements-lock.txt').read_text().splitlines()
        if line and not line.startswith('#')
        for name, version in [line.split('==')]
    }
    for name, version in lock.items():
        package = distribution(name)
        assert package.version == version
        for raw in package.requires or []:
            requirement = Requirement(raw)
            if requirement.marker and not requirement.marker.evaluate({'extra': ''}):
                continue
            dependency = canonicalize_name(requirement.name)
            assert dependency in lock
            assert lock[dependency] in requirement.specifier
