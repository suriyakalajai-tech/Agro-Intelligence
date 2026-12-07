import networkx as nx
EDGES=[("Nairobi","Addis Ababa",1400,25,850),("Addis Ababa","Lagos",4200,76,2200),
("Lagos","Paris",4700,90,2800),("Paris","Rotterdam",450,9,220),("Rotterdam","Milan",830,15,410),
("Chicago","Toronto",840,14,390),("Toronto","Paris",6000,110,3300),("Mexico City","Chicago",2900,55,1900),
("Sao Paulo","Buenos Aires",1670,30,1100),("Buenos Aires","Lagos",6800,140,4200),
("Bangkok","Delhi",2900,54,1750),("Bangkok","Tokyo",4600,88,3000),("Tokyo","Sydney",7800,155,5100),
("Sydney","Singapore",6300,125,4400),("Singapore","Bangkok",1430,28,900)]
def route(a,b,weight):
    if weight not in ["distance","time","cost"]: raise ValueError("weight must be distance, time or cost")
    g=nx.Graph()
    for x,y,km,h,usd in EDGES:g.add_edge(x,y,distance=km,time=h,cost=usd)
    if a not in g or b not in g: raise ValueError("Unknown node. Check the available demo route nodes.")
    path=nx.dijkstra_path(g,a,b,weight=weight)
    total=sum(g[x][y][weight] for x,y in zip(path,path[1:]))
    return {"origin":a,"destination":b,"weight":weight,"path":path,"total_weight":total,
      "data_status":"DEMO_NETWORK","warning":"Illustrative network only; not a live or operational shipping route."}
