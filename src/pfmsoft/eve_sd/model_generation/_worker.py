"""Internal subprocess entry point; stdin and stdout carry typed JSON only."""

import sys

import msgspec

from pfmsoft.eve_sd.model_generation.exercise import ExerciseRequest, run_exercise

if __name__ == "__main__":
    request = msgspec.json.decode(sys.stdin.buffer.read(), type=ExerciseRequest)
    sys.stdout.buffer.write(msgspec.json.encode(run_exercise(request)))
