"""Entry point used by Gradle (task :generateAssets): builds all graphics, music and sound effects."""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [('art', 'art/gen_art.py'), ('sfx', 'audio/gen_sfx.py'), ('music', 'audio/gen_music.py')]

if __name__ == '__main__':
    only = sys.argv[1:]
    for name, script in STEPS:
        if only and name not in only:
            continue
        p = os.path.join(HERE, script)
        if not os.path.exists(p):
            print(f'[assets] skip {name}: {script} missing')
            continue
        t = time.time()
        print(f'[assets] {name} ...', flush=True)
        subprocess.check_call([sys.executable, p])
        print(f'[assets] {name} done in {time.time() - t:.1f}s', flush=True)
