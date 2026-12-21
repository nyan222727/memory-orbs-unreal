from pathlib import Path
import builtins
import runpy

CONTENT = Path(__file__).resolve().parents[1]
# story_extras.py runs orb_study's tick itself, so keep orb_study's globals.
builtins._memory_orbs_study = runpy.run_path(str(CONTENT / 'MemoryOrbs' / 'haohao' / 'orb_study.py'))
runpy.run_path(str(CONTENT / 'MemoryOrbs' / 'Python' / 'player_motion.py'))
runpy.run_path(str(CONTENT / 'MemoryOrbs' / 'Python' / 'night_lights.py'))
runpy.run_path(str(CONTENT / 'MemoryOrbs' / 'Story' / 'story_extras.py'))
