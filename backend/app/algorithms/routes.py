from __future__ import annotations
import heapq

NODES = {
 "Chennai": (13.0827,80.2707), "Bengaluru": (12.9716,77.5946), "Hyderabad": (17.3850,78.4867),
 "Mumbai": (19.0760,72.8777), "Delhi": (28.6139,77.2090), "Kolkata": (22.5726,88.3639),
 "Bangkok": (13.7563,100.5018), "Singapore": (1.3521,103.8198)
}
EDGES = [
 ("Chennai","Bengaluru",350,6),("Chennai","Hyderabad",625,11),("Bengaluru","Hyderabad",570,10),
 ("Hyderabad","Mumbai",710,13),("Mumbai","Delhi",1150,20),("Delhi","Kolkata",1300,23),
 ("Chennai","Kolkata",1660,29),("Chennai","Singapore",2900,52),("Singapore","Bangkok",1430,26)
]

def shortest_route(source: str, target: str, weight: str = "distance"):
    if source not in NODES or target not in NODES:
        raise ValueError("Choose two supported demonstration network nodes.")
    if weight not in ("distance","time","cost"):
        raise ValueError("Weight must be distance, time, or cost.")
    graph = {n: [] for n in NODES}
    for a,b,km,hours in EDGES:
        cost = km if weight == "distance" else (hours if weight == "time" else km * .82)
        graph[a].append((b,cost,km,hours)); graph[b].append((a,cost,km,hours))
    queue=[(0,source,[])]; seen={}
    while queue:
        total,node,path=heapq.heappop(queue)
        if node in seen: continue
        seen[node]=total; path=path+[node]
        if node == target:
            legs=[]
            for a,b in zip(path,path[1:]):
                edge=next(e for e in graph[a] if e[0]==b)
                legs.append({"from":a,"to":b,"distance_km":edge[2],"hours":edge[3]})
            return {"path":path,"legs":legs,"distance_km":sum(x["distance_km"] for x in legs),"estimated_hours":sum(x["hours"] for x in legs),"optimization":weight,"status":"Illustrative network only"}
        for nxt,cost,km,hours in graph[node]:
            if nxt not in seen: heapq.heappush(queue,(total+cost,nxt,path))
    return {"path":[],"legs":[],"distance_km":0,"estimated_hours":0,"optimization":weight,"status":"No path"}
