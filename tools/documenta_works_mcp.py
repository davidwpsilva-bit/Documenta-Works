"""Compatibility entry: current-access product server, no pilot catalog fallback."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from documenta_works.bootstrap import mcp_main as main
if __name__=="__main__": main()
