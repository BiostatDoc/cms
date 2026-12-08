from contextlib import AbstractContextManager, nullcontext
from typing import Any

import pytest
from pydantic import ValidationError

ok = nullcontext()


def raises(pattern: str) -> AbstractContextManager[Any]:
    return pytest.raises(ValidationError, match=pattern)
