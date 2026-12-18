import math
import subprocess
import sys
from pathlib import Path

sys.path[:0] = ["tests", "."]
import run_portability as p  # noqa: E402

Path("polar.cpp").write_text(
    r"""
#include <cmath>
#include <cstdio>
int main(){
 volatile double x=1,y=2,e=101;
 double r=std::hypot(x,y), t=std::atan2(y,x)*e;
 for(double m:{std::pow(r,e),double(std::pow((long double)r,(long double)e)),std::pow(r,101.0)}){
   std::printf("RESULT %.17g %.17g %.17g %.17g %.17g\n",r,t,m,m*std::cos(t),m*std::sin(t));
 }
}
""".replace("#include <cmath>", "#include <cmath>\n#include <initializer_list>")
)
flags, libs = p.PROFILES[sys.argv[1]]
subprocess.run(
    ["g++", *flags, "polar.cpp", "-o", "polar.exe", *libs], check=True
)
subprocess.run([Path("polar.exe").resolve()], check=True)
print(
    "RESULT Python",
    math.hypot(1, 2),
    math.atan2(2, 1) * 101,
    math.pow(math.hypot(1, 2), 101),
    (1 + 2j) ** 101,
)
