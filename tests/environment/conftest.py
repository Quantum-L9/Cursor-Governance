"""Collect ``program_execution/`` here although the root ``conftest.py`` ignores it.

``make test-fast`` lists both ``tests/environment`` and
``tests/environment/program_execution``, the second to get past the root
``collect_ignore``. pytest 9 drops a path that lies under another one it is given, so
only ``tests/environment`` was walked and the folder stayed ignored, even when Core
selected a file in it (Core run 52609457924). pytest reads the nearest ``collect_ignore``
above a path; this one is nearer than the root's and hides nothing.
"""

collect_ignore: list[str] = []
