import re
import tomllib
from pathlib import Path

import pathspec
import pytest
import yaml
from dotenv import dotenv_values

LAB = Path(__file__).resolve().parents[1]


def test_dockerfile_multistage_nonroot_healthcheck():
    text = (LAB / 'Dockerfile').read_text(encoding='utf-8')
    text = re.sub(r'\\\r?\n', ' ', text)
    instructions = [(m.group(1).upper(), m.group(2)) for line in text.splitlines() if (m := re.match(r'^\s*([A-Za-z]+)\s+(.+)', line))]
    assert sum(command == 'FROM' for command, _ in instructions) >= 2
    runtime = instructions[max(i for i, (command, _) in enumerate(instructions) if command == 'FROM'):]
    users = [value for command, value in runtime if command == 'USER']
    assert users and users[-1].split(':')[0].lower() not in ('root', '0')
    assert any(command == 'HEALTHCHECK' and value.upper() != 'NONE' for command, value in runtime)


def test_compose_services():
    config = yaml.safe_load((LAB / 'docker-compose.yml').read_text(encoding='utf-8'))
    assert {'agent', 'redis'} <= config['services'].keys()
    assert config['services']['agent'].get('build')
    assert config['services']['redis']['image'].startswith('redis:')


def assert_no_secrets(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if re.search(r'api[_-]?key|secret|password|token', key, re.I):
                assert child in ('', None) or (isinstance(child, str) and child.startswith('${')), key
            assert_no_secrets(child)
        if re.search(r'api[_-]?key|secret|password|token', str(value.get('key', '')), re.I):
            assert value.get('value') in ('', None), value['key']
    elif isinstance(value, list):
        for item in value:
            assert_no_secrets(item)
    elif isinstance(value, str):
        assert not re.search(r'\bsk-[A-Za-z0-9_-]{16,}|://[^/\s:]+:[^@\s]+@', value)


@pytest.mark.parametrize('filename', ['railway.toml', 'render.yaml'])
def test_deployment_config_parse_without_secrets(filename):
    text = (LAB / filename).read_text(encoding='utf-8')
    parsed = tomllib.loads(text) if filename.endswith('.toml') else yaml.safe_load(text)
    assert isinstance(parsed, dict) and parsed
    assert_no_secrets(parsed)


def test_env_example_has_no_real_key():
    values = dotenv_values(LAB / '.env.example')
    assert 'AGENT_API_KEY' in values
    assert values['AGENT_API_KEY'] in ('', None, 'your-api-key', 'replace-me', 'changeme')
    assert_no_secrets({key: value for key, value in values.items() if key != 'AGENT_API_KEY'})


@pytest.mark.parametrize('path', [LAB.parent / '.gitignore', LAB / '.dockerignore'])
def test_env_excluded(path):
    spec = pathspec.PathSpec.from_lines('gitwildmatch', path.read_text(encoding='utf-8').splitlines())
    assert spec.match_file('.env')
