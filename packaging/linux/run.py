import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().with_name("site-packages")))

from documenta_works.cli import main

raise SystemExit(main())
