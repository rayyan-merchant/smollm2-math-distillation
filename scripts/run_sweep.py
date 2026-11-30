"""T4.3 fixed-LR entrypoint; no learning-rate search or automatic GPU dispatch."""

from tinymath.train.orchestration import main

if __name__ == "__main__":
    main("selection")
