"""Terrain découpé autour de l'emprise chaussée + accotements."""
import math


def mesh(points, rows, sampler, opts):
    import shapely as sh
    center = sh.LineString([p[:2] for p in points])
    outer = center.buffer(opts['terrain_width'], cap_style='flat')
    strips = [sh.Polygon([a[0][:2], b[0][:2], b[-1][:2], a[-1][:2]])
              for a,b in zip(rows, rows[1:])]
    if any(not poly.is_valid for poly in strips):
        raise ValueError('Accotement replié. Réduire la largeur ou corriger le tracé.')
    road = sh.union_all(strips)
    area = outer.difference(road)
    if area.is_empty:
        raise ValueError('Élargir la zone de terrain au-delà des accotements.')
    # Ces segments 3D permettent de raccorder les nœuds de grille créés
    # au milieu d’une arête du maillage routier par interpolation linéaire.
    edges = [sh.LineString([a[k], b[k]]) for a,b in zip(rows,rows[1:]) for k in (0,-1)]
    edges += [sh.LineString([a,b]) for row in (rows[0],rows[-1]) for a,b in zip(row,row[1:])]
    tree = sh.STRtree(edges)
    vertices, uv, faces, indices = [], [], [], {}
    def vertex(xy):
        if xy not in indices:
            x,y = xy
            pt = sh.Point(x,y)
            edge = edges[tree.nearest(pt)]
            z = (edge.interpolate(edge.project(pt)).z if edge.distance(pt) < 1e-7
                 else sampler(x,y))
            indices[xy] = len(vertices)
            vertices.append([x,y,z])
            uv.append(sampler.ortho_uv(x,y) if opts.get('ortho') else [x/4,y/4])
        return indices[xy]
    step = opts['terrain_step']
    xmin,ymin,xmax,ymax = area.bounds
    cols = range(math.floor(xmin/step), math.ceil(xmax/step))
    rows_y = range(math.floor(ymin/step), math.ceil(ymax/step))
    if len(cols)*len(rows_y)>120000:
        raise ValueError('Emprise trop dense. Augmenter le pas du terrain.')
    sh.prepare(area)
    for iy in rows_y:
        for ix in cols:
            cell = sh.box(ix*step,iy*step,(ix+1)*step,(iy+1)*step)
            if not area.intersects(cell):
                continue
            patch = cell if area.covers(cell) else area.intersection(cell)
            for tri in sh.constrained_delaunay_triangles(patch).geoms:
                if tri.area <= 1e-8:
                    continue
                corners = list(tri.exterior.coords)[:3]
                if not tri.exterior.is_ccw:
                    corners.reverse()
                faces.append([vertex(p) for p in corners])
    return dict(name='1GRASS_TERRAIN',vertices=vertices,uv=uv,faces=faces,
                material='ortho' if opts.get('ortho') else 'grass')
