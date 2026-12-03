# usage: bash check.sh <tag>  -> renders 4 states + parity into out/, prints parity diff, measure, falloff
# needs the local server: python -m http.server 8772 in calibration/  (Edge via Playwright channel="msedge"; never run playwright install)
set -e
D="$(cd "$(dirname "$0")" && pwd)"; T=$1; U=http://localhost:8772/round2-threejs.html
cd "$D"
python -X utf8 shotmany.py $U out/$T-grid.png "{mode:'grid',tone:'olive',t:0,seed:0}" out/$T-blinds.png "{mode:'blinds',tone:'olive',t:0,seed:0}" out/$T-leaves.png "{mode:'leaves',tone:'olive',t:0,seed:0}" out/$T-teal.png "{mode:'grid',tone:'teal',t:0,seed:0}" | tail -1
python -X utf8 shotmany.py "$U?parity=1" out/par-$T.png "{}" | tail -1
python -X utf8 -c "
import numpy as np; from PIL import Image
a=np.asarray(Image.open('ref/par-after.png').convert('RGB')); b=np.asarray(Image.open('out/par-$T.png').convert('RGB'))
print('parity diff px:', int((a!=b).any(axis=2).sum()))"
cd "$D/.."
python -X utf8 measure.py $D/out/$T-grid.png $D/out/$T-blinds.png $D/out/$T-leaves.png $D/out/$T-teal.png 2>&1 | grep "/10"
python -X utf8 falloff.py --wall 0,0,1,.66 $D/out/$T-grid.png $D/out/$T-blinds.png $D/out/$T-leaves.png $D/out/$T-teal.png 2>&1 | tail -4 | awk -F'|' '{print $2,$9,$10}'
