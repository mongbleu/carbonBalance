# Source this to run python in the geo-cbh conda env with GDAL/PROJ data paths set.
# Usage:  source scripts/landcover/_env.sh ; "$GEOPY" myscript.py
ENV="/c/Users/user/anaconda3/envs/geo-cbh"
export GDAL_DATA="$ENV/Library/share/gdal"
export PROJ_LIB="$ENV/Library/share/proj"
export GEOPY="$ENV/python.exe"
