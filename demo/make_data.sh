#!/usr/bin/env bash
# Rebuilds assets/data.js from the app's texts and the server's farming tables.
set -euo pipefail
cd "$(dirname "$0")/../server"
node -e '
const s=require("fs").readFileSync("../app/lib/core/strings.dart","utf8");
const S=eval("({"+s.split("const strings = <String, List<String>>{")[1].split("\n};")[0]+"})"),I=eval("({"+s.split("const cropIcons = {")[1].split("\n};")[0]+"})");
console.log(JSON.stringify({S,I}))' | .venv/bin/python -c '
import json,sys,dataclasses
from app import agronomy as a, advisory as v, recommend as r
d=json.load(sys.stdin)
d.update(CROPS={k:dataclasses.asdict(c) for k,c in a.CROPS.items()},TREAT=a.TREATMENTS,LEVELS=a.LEVELS,KC=a.KC,RAW=a.SOIL_RAW_MM,EFF=a.IRRIGATION_EFFICIENCY,SRC=a.SOURCE_MM,STAGES=a.STAGES,ENDS=a.STAGE_ENDS,ENDSBY=a.STAGE_ENDS_BY_CROP,LSTAGES=a.LEAFY_STAGES,LENDS=a.LEAFY_ENDS,PSTAGES=a.PERENNIAL_STAGES,GROUPS=a.GROUPS,COMMON=sorted(a.COMMON),NPK=r.DEFAULT_NPK,STORED=r.STORED_MM,W=r.WEIGHTS,FUNGAL=v.FUNGAL)
open("../demo/assets/data.js","w").write("var D="+json.dumps(d,ensure_ascii=False)+";")'
