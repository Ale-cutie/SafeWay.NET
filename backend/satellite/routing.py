import osmnx as ox
import networkx as nx
from shapely.geometry import shape,LineString,box
from shapely.ops import unary_union
def calculate_route(start_lat,start_lon,end_lat,end_lon,risk_geojson,radius_km=5,network_type='walk'):
    graph=ox.graph_from_point(((start_lat+end_lat)/2,(start_lon+end_lon)/2),dist=radius_km*1000,network_type=network_type)
    hazards=unary_union([shape(f['geometry']) for f in risk_geojson['features'] if f['properties'].get('status')!='unknown'])
    unknown=unary_union([shape(f['geometry']) for f in risk_geojson['features'] if f['properties'].get('status')=='unknown'])
    bounds=risk_geojson.get('metadata',{}).get('bounds'); coverage=box(*bounds) if bounds else None
    start=ox.distance.nearest_nodes(graph,X=start_lon,Y=start_lat); end=ox.distance.nearest_nodes(graph,X=end_lon,Y=end_lat)
    blocked=[]
    for u,v,k,d in graph.edges(keys=True,data=True):
        road=d.get('geometry',LineString([(graph.nodes[u]['x'],graph.nodes[u]['y']),(graph.nodes[v]['x'],graph.nodes[v]['y'])]))
        if road.intersects(hazards): blocked.append((u,v,k)); continue
        risk=0.5 if road.intersects(unknown) or coverage is None or not coverage.covers(road) else 0
        d['risk']=risk; d['risk_cost']=d.get('length',1)*(1+5*risk)
    graph.remove_edges_from(blocked)
    try: route=nx.shortest_path(graph,start,end,weight='risk_cost')
    except nx.NetworkXNoPath: return {'status':'no_route','message':'No alternative route found'}
    coords=[]; total=uncertain=0
    for u,v in zip(route[:-1],route[1:]):
        edge=min(graph.get_edge_data(u,v).values(),key=lambda e:e['risk_cost'])
        length=edge.get('length',0); total+=length
        if edge['risk']: uncertain+=length
        origin=(graph.nodes[u]['x'],graph.nodes[u]['y']); dest=(graph.nodes[v]['x'],graph.nodes[v]['y'])
        points=list(edge['geometry'].coords) if 'geometry' in edge else [origin,dest]
        if sum((a-b)**2 for a,b in zip(points[-1],origin))<sum((a-b)**2 for a,b in zip(points[0],origin)): points.reverse()
        coords.extend([float(x),float(y)] for x,y in points)
    if not coords: return {'status':'same_location','distance_m':0}
    return {'status':'success','distance_m':round(total,2),'unknown_distance_m':round(uncertain,2),'excluded_road_segments':len(blocked),'route':{'type':'Feature','geometry':{'type':'LineString','coordinates':coords},'properties':{'verified_safe':False}}}
