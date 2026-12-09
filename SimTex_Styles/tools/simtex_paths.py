"""
Where SimTex_Styles keeps its own files, and where the ReMoM checkout it reads lives.

  HOME     STU-Extras/SimTex_Styles (this folder's parent)
  DOC_DIR  HOME/doc: the SimTex-* tables and write-ups (outputs, and the hand-kept SimTex-MoO2-Counterparts.fwv)
  REMOM    the ReMoM checkout: its MoM/src + MoX/src (function scans, the counterparts checker) and doc/@MoO2 (ORION2.asm and
           the Watcom debug-info modules).  Taken from, in order: `--remom PATH` (or `--remom=PATH`) on the command line,
           the REMOM_DIR environment variable, then the sibling checkout STU/devel/ReMoM.

Every script that takes arguments also declares --remom in its own parser (add_remom_argument), so `--help` shows it; the
value itself is read here, at import, because the scripts compute their paths at module level.
"""

import os
import sys

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_DIR = os.path.join(HOME, 'doc')
DEFAULT_REMOM = os.path.join(os.path.dirname(os.path.dirname(HOME)), 'ReMoM')   # STU/devel/STU-Extras/SimTex_Styles -> STU/devel/ReMoM


def _remom_from_command_line(argv):
    for k, arg in enumerate(argv):
        if arg == '--remom' and k + 1 < len(argv):
            return argv[k + 1]
        if arg.startswith('--remom='):
            return arg[len('--remom='):]
    return None


REMOM = os.path.abspath(_remom_from_command_line(sys.argv[1:]) or os.environ.get('REMOM_DIR') or DEFAULT_REMOM)
if not os.path.isdir(os.path.join(REMOM, 'MoM', 'src')):
    sys.exit(f'simtex_paths: {REMOM} is not a ReMoM checkout (no MoM/src); give --remom PATH or set REMOM_DIR')


def add_remom_argument(parser):
    parser.add_argument('--remom', metavar='PATH', help=f'the ReMoM checkout to read (default: REMOM_DIR, else {DEFAULT_REMOM}); now {REMOM}')
