"""Compatibility entry point; delegates to the guarded immutable release runner."""
from driftguard.pipeline.release import main

if __name__ == "__main__":
    main()
