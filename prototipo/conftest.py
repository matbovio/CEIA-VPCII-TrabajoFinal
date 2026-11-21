# Hace que pytest encuentre los módulos de prototipo/ (contratos, postproceso, ...) desde tests/.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
