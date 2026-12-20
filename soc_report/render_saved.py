"""Regenerate presentation from saved immutable trace, no additional inference."""
import argparse,json
from pathlib import Path
from .renderer import render
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('run',type=Path);a=p.parse_args()
    render(a.run,json.loads((a.run/'assessment.json').read_text()),json.loads((a.run/'metrics.json').read_text()),True)
