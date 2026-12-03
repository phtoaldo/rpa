import pytest

from robo.config import Settings


@pytest.fixture
def settings(tmp_path):
    # _env_file=None: testes não dependem do .env da máquina
    return Settings(_env_file=None, base_dir=tmp_path, max_retries_item=2,
                    max_consecutive_system_errors=3)
