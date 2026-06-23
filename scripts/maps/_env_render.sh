# Source this to run python in the geo-ml3 conda env (working matplotlib raster + geopandas 1.0.1).
# geo-cbh's matplotlib Agg backend crashes natively on render → use geo-ml3 for all map figures.
# Usage:  source scripts/maps/_env_render.sh ; "$RENDERPY" myscript.py
ENV="/c/Users/user/anaconda3/envs/geo-ml3"
export GDAL_DATA="$ENV/Library/share/gdal"
export PROJ_LIB="$ENV/Library/share/proj"
export RENDERPY="$ENV/python.exe"
