"""Repérer les glissières cartographiées dans un extrait OSM déjà téléchargé."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from pyproj import Transformer
from dev.guardrail_candidates import screen


def candidates(project,root):
    tr=Transformer.from_crs(4326,2154,always_xy=True)
    nodes={n.get('id'):tr.transform(float(n.get('lon')),float(n.get('lat'))) for n in root.findall('node')}
    barriers=[]
    for way in root.findall('way'):
        if way.find("tag[@k='barrier'][@v='guard_rail']") is None:
            continue
        run=[]
        for ref in [n.get('ref') for n in way.findall('nd')]+[None]:
            if ref in nodes:
                run.append(nodes[ref])
            else:
                if len(run)>1:
                    barriers.append(dict(id='osm/way/'+way.get('id'),points=run))
                run=[]
    axis=[tr.transform(*xy) for xy in project['route']['geo']]
    result=screen(dict(axis=axis,barriers=barriers))
    result.update(source='© OpenStreetMap contributors, ODbL',crs='EPSG:2154')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project',type=Path)
    p.add_argument('osm',type=Path)
    p.add_argument('-o',type=Path,required=True)
    args=p.parse_args()
    result=candidates(json.loads(args.project.read_bytes()),ET.parse(args.osm).getroot())
    args.o.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
