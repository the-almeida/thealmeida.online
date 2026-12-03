"""Recorta um NetCDF GOES (grade fixa ABI, com x/y em radianos e goes_imager_projection) na caixa
lat -29..-24.5, lon -51..-47.5. Mantem variaveis/atributos originais, fatia em y/x, grava NetCDF4 com zlib.
Uso: python3 -I crop_goes.py entrada.nc saida.nc"""
import sys, numpy as np, netCDF4 as nc
from pyproj import Proj
LAT0, LAT1, LON0, LON1 = -29.0, -24.5, -51.0, -47.5
def crop(src, dst, pad=2):
    s = nc.Dataset(src)
    pr = s.variables["goes_imager_projection"]; H = float(pr.perspective_point_height)
    p = Proj(proj="geos", h=H, lon_0=float(pr.longitude_of_projection_origin), sweep=pr.sweep_angle_axis,
             a=float(pr.semi_major_axis), b=float(pr.semi_minor_axis))
    s.set_auto_maskandscale(True)
    x = s.variables["x"][:] ; y = s.variables["y"][:]
    lons = np.linspace(LON0, LON1, 50); lats = np.linspace(LAT0, LAT1, 50)
    LO, LA = np.meshgrid(lons, lats); X, Y = p(LO, LA); X = X / H; Y = Y / H
    xi = np.where((x >= X.min()) & (x <= X.max()))[0]; yi = np.where((y >= Y.min()) & (y <= Y.max()))[0]
    x0, x1 = max(xi.min()-pad, 0), min(xi.max()+pad+1, len(x)); y0, y1 = max(yi.min()-pad, 0), min(yi.max()+pad+1, len(y))
    s.set_auto_maskandscale(False)
    d = nc.Dataset(dst + ".tmp", "w", format="NETCDF4")
    d.setncatts({a: s.getncattr(a) for a in s.ncattrs()})
    d.setncattr("evita_chuva_crop", f"lat {LAT0}..{LAT1}, lon {LON0}..{LON1}; y[{y0}:{y1}] x[{x0}:{x1}] of original full disk grid")
    for name, dim in s.dimensions.items():
        n = {"x": x1-x0, "y": y1-y0}.get(name, None if dim.isunlimited() else len(dim))
        d.createDimension(name, n)
    for name, v in s.variables.items():
        fill = v.getncattr("_FillValue") if "_FillValue" in v.ncattrs() else None
        o = d.createVariable(name, v.dtype, v.dimensions, zlib=True, complevel=6, shuffle=True, fill_value=fill)
        o.setncatts({a: v.getncattr(a) for a in v.ncattrs() if a != "_FillValue"})
        sl = tuple(slice(y0, y1) if dd == "y" else slice(x0, x1) if dd == "x" else slice(None) for dd in v.dimensions)
        o[...] = v[sl] if v.dimensions else v.getValue()
    d.close(); s.close()
    import os; os.replace(dst + ".tmp", dst)
    return (y1-y0, x1-x0)
if __name__ == "__main__":
    print(crop(sys.argv[1], sys.argv[2]))
