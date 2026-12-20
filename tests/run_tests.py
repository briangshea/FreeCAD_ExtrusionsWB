"""Headless runner for the Extrusions workbench test suite.

    FreeCADCmd tests/run_tests.py

Exists because ``unittest.main()`` does not emit output under FreeCADCmd:
the interpreter does not treat the test file as ``__main__`` in a way that
reaches the report.  Running the loader explicitly and printing a summary
gives usable output and an exit code.
"""

import os
import sys
import traceback
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON_ROOT = os.path.dirname(HERE)
for path in (HERE, ADDON_ROOT, os.path.join(ADDON_ROOT, "Functions"),
             os.path.join(ADDON_ROOT, "Commands")):
    if path not in sys.path:
        sys.path.insert(0, path)

import FreeCAD  # noqa: E402


def main():
    try:
        import test_extrusions
    except Exception:
        traceback.print_exc()
        return 1

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(test_extrusions)
    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)

    print()
    print("=" * 62)
    print("ran   : %d" % result.testsRun)
    print("ok    : %d" % (result.testsRun - len(result.failures)
                          - len(result.errors)))
    print("failed: %d" % len(result.failures))
    print("errors: %d" % len(result.errors))
    print("=" * 62)

    if result.failures:
        print("\nFAILURES")
        for case, text in result.failures:
            print("  %s" % case)
            print(text)
    if result.errors:
        print("\nERRORS")
        for case, text in result.errors:
            print("  %s" % case)
            print(text)

    return 0 if result.wasSuccessful() else 1


# FreeCADCmd executes the file with __name__ set to the module stem, not
# "__main__", so an ``if __name__ == "__main__"`` guard never fires and the
# suite silently does nothing.  Run unconditionally.
_code = main()
print("RESULT: %s" % ("PASS" if _code == 0 else "FAIL"))
sys.stdout.flush()
