import os
import tempfile

# Every test run uses its own data folder and never calls an AI model.
os.environ.setdefault("RDK_DATA", tempfile.mkdtemp(prefix="rdk-test-"))
os.environ["RDK_LLM_DISABLE"] = "1"
