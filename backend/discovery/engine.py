"""Bounded, inspectable graph navigation. Scores express utility, never truth."""
import heapq
import math
import re
from collections import Counter
from functools import cached_property
import networkx as nx
from pydantic import BaseModel, ConfigDict, Field, field_validator
from backend.models import Bundle
from backend.graph.engine import GraphEngine

DEFAULT_WEIGHTS = {'semantic_relevance':.25,'evidence_quality':.15,'provenance':.15,
                   'disciplinary_diversity':.15,'unexpectedness':.1,'path_efficiency':.2}
PROVENANCE = {'curated':.9,'editorial':.5,'wikidata_statement':.45,'wikipedia_link':.25,'algorithmic':.15}
STOP = {'what','why','how','does','can','the','a','an','is','of','to','and','in','at','all','we','it'}


class RankingConfig(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    weights: dict[str,float] = Field(default_factory=lambda:dict(DEFAULT_WEIGHTS))
    unsupported_penalty: float = Field(default=.25,ge=0,le=1)
    max_hops: int = Field(default=6,ge=1,le=10)
    candidate_paths: int = Field(default=24,ge=1,le=100)
    expansion_budget: int = Field(default=5000,ge=10,le=20000)

    @field_validator('weights')
    @classmethod
    def valid_weights(cls,value):
        if not value or set(value)-set(DEFAULT_WEIGHTS) or any(not math.isfinite(v) or v<0 for v in value.values()) or sum(value.values())<=0:
            raise ValueError('Weights must be finite nonnegative known signals with positive total')
        total=sum(value.values())
        return {k:value.get(k,0)/total for k in DEFAULT_WEIGHTS}


class DiscoveryEngine:
    def __init__(self,bundle:Bundle,config:RankingConfig|None=None):
        self.config=config or RankingConfig()
        self.records={r.id:r.model_dump(mode='json') for r in bundle.records}
        multi=GraphEngine(bundle).graph
        if multi.number_of_nodes()>2000 or multi.number_of_edges()>20000:
            raise ValueError('Discovery supports at most 2000 nodes and 20000 relationships per local graph')
        self.graph=nx.Graph()
        self.graph.add_nodes_from(sorted(multi.nodes(data=True)))
        for _,_,edge in sorted(multi.edges(data=True),key=lambda row:row[2]['id']):
            a,b=edge['source'],edge['target']
            if a==b: continue
            quality=self.edge_quality(edge)
            cost=1+1.5*(1-quality)+(.5 if not edge['evidence'] else 0)
            existing=self.graph.get_edge_data(a,b)
            if existing is None or (cost,edge['id'])<(existing['cost'],existing['record']['id']):
                self.graph.add_edge(a,b,cost=cost,record=edge)

    def require(self,node):
        if node not in self.graph: raise KeyError(node)

    def evidence_quality(self,edge):
        evidence=[self.records[s] for s in edge['evidence'] if s in self.records and self.records[s]['kind']=='source']
        if not evidence:return 0.0
        # Bibliographic completeness only; no claim of scientific quality assessment.
        return sum(sum(bool(s.get(k)) for k in ('url','attribution','license','revision_id'))/4 for s in evidence)/len(evidence)

    def edge_quality(self,edge):
        return .5*self.evidence_quality(edge)+.5*(1 if edge['review_status']=='reviewed' else PROVENANCE[edge['provenance']])

    def similarity(self,a,b):
        self.require(a);self.require(b)
        left,right=set(self.graph[a]),set(self.graph[b])
        return {'common_neighbors':len(left&right),'jaccard':len(left&right)/len(left|right) if left|right else 0.0}

    def relevance(self,a,b):
        x,y=self.graph.nodes[a],self.graph.nodes[b]
        def features(node):
            words=set(re.findall(r'\w+',(' '.join([node.get('title',''),node.get('text',''),node.get('summary','')])).lower()))-STOP
            return words|set(node.get('concepts',[]))|({node['id']} if node['kind']=='concept' else set())
        left,right=features(x),features(y)
        lexical=len(left&right)/len(left|right) if left|right else 0
        return .5*lexical+.5*self.similarity(a,b)['jaccard']

    def weighted_paths(self,start,end,k=3):
        self.require(start);self.require(end)
        if not 1<=k<=100:raise ValueError('k must be 1..100')
        if start==end or not nx.has_path(self.graph,start,end):return []
        # Uniform-cost enumeration of bounded simple paths; a hard expansion budget
        # prevents exponential path enumeration from blocking the local server.
        heap=[(0.0,(start,))];paths=[];expanded=0
        while heap and len(paths)<k and expanded<self.config.expansion_budget:
            cost,path=heapq.heappop(heap);expanded+=1
            if path[-1]==end:
                paths.append(list(path));continue
            if len(path)-1>=self.config.max_hops:continue
            for neighbor in sorted(self.graph[path[-1]]):
                if neighbor not in path:
                    heapq.heappush(heap,(cost+self.graph[path[-1]][neighbor]['cost'],(*path,neighbor)))
            if len(heap)>self.config.expansion_budget:
                heap=heapq.nsmallest(self.config.expansion_budget,heap);heapq.heapify(heap)
        return paths

    def explain_path(self,path):
        if len(path)<2 or len(path)-1>self.config.max_hops or len(set(path))!=len(path):
            raise ValueError('A discovery path must be simple and contain 1..max_hops edges')
        for node in path:self.require(node)
        edges=[]
        for a,b in zip(path,path[1:]):
            if not self.graph.has_edge(a,b):raise ValueError('Unsupported path step')
            edge=self.graph[a][b]['record']
            edges.append({**edge,'traversed_reverse':edge['source']!=a})
        origin,target=path[0],path[-1]
        origin_disc=set(self.graph.nodes[origin]['disciplines'])
        all_disc={d for n in path for d in self.graph.nodes[n]['disciplines']}
        new_disc=all_disc-origin_disc
        support=sum(bool(e['evidence']) and e['review_status']=='reviewed' for e in edges)/len(edges)
        signals={
            'semantic_relevance':self.relevance(origin,target),
            'evidence_quality':sum(self.evidence_quality(e) for e in edges)/len(edges),
            'provenance':sum(1 if e['review_status']=='reviewed' else PROVENANCE[e['provenance']] for e in edges)/len(edges),
            'disciplinary_diversity':len(new_disc)/len(all_disc) if all_disc else 0,
            'unexpectedness':(1-self.similarity(origin,target)['jaccard'])*min(1,(len(path)-2)/3),
            'path_efficiency':1/len(edges),
            'unsupported_penalty':1-support,
        }
        score=max(0,min(1,sum(self.config.weights[k]*signals[k] for k in DEFAULT_WEIGHTS)-self.config.unsupported_penalty*signals['unsupported_penalty']))
        source_ids=sorted({s for e in edges for s in e['evidence']})
        return {'target':target,'score':round(score,8),'signals':{k:round(v,8) for k,v in signals.items()},
                'path':list(path),'nodes':[self.graph.nodes[n] for n in path],'relationships':edges,
                'sources':[self.records[s] for s in source_ids if s in self.records and self.records[s]['kind']=='source'],
                'review_status':'candidate','provenance':'algorithmic',
                'explanation':f'A supported navigation route of {len(edges)} steps spans {len(all_disc)} disciplines, including {len(new_disc)} outside the origin. Ranking balances inspectable relevance, evidence metadata, provenance, diversity, unexpectedness and length; unreviewed or unsupported steps are penalized. Reverse steps are navigation only, not inverted semantic claims.'}

    def connect(self,start,end,k=3):
        paths=self.weighted_paths(start,end,min(100,max(k,self.config.candidate_paths)))
        ranked=[self.explain_path(p) for p in paths]
        return sorted(ranked,key=lambda r:(-r['score'],len(r['path']),r['path']))[:k]

    def personalized_pagerank(self,origin,alpha=.85,tolerance=1e-10,iterations=150):
        self.require(origin)
        nodes=list(self.graph);p={n:float(n==origin) for n in nodes}
        for _ in range(iterations):
            updated={n:0.0 for n in nodes};updated[origin]=1-alpha
            for a in nodes:
                if not self.graph[a]:updated[origin]+=alpha*p[a];continue
                total=sum(1/self.graph[a][b]['cost'] for b in self.graph[a])
                for b in self.graph[a]:updated[b]+=alpha*p[a]/self.graph[a][b]['cost']/total
            if sum(abs(updated[n]-p[n]) for n in nodes)<tolerance:
                p=updated;break
            p=updated
        return p

    @cached_property
    def communities(self):
        if not self.graph.number_of_edges():return [[n] for n in self.graph]
        groups=nx.community.greedy_modularity_communities(self.graph,weight=None)
        return sorted([sorted(g) for g in groups],key=lambda g:g[0])

    @cached_property
    def betweenness(self):
        return nx.betweenness_centrality(self.graph,k=min(128,len(self.graph)) if len(self.graph)>128 else None,weight='cost',seed=0)

    def analysis(self,origin):
        self.require(origin)
        cross=Counter()
        for a,b in self.graph.edges:
            for x in self.graph.nodes[a]['disciplines']:
                for y in self.graph.nodes[b]['disciplines']:
                    if x!=y:cross[tuple(sorted((x,y)))]+=1
        return {'similarity':{n:self.similarity(origin,n) for n in self.graph if n!=origin},
                'personalized_pagerank':self.personalized_pagerank(origin),'betweenness':self.betweenness,
                'communities':self.communities,'cross_disciplinary':[{'disciplines':list(k),'edges':v} for k,v in sorted(cross.items())],
                'config':self.config.model_dump(),'notice':'Graph metrics and evidence metadata are descriptive proxies, not factual confidence.'}

    def bridges(self,origin,limit=5):
        self.require(origin)
        membership={n:i for i,c in enumerate(self.communities) for n in c}
        candidates=[]
        for n in self.graph:
            if n==origin or self.graph.nodes[n]['kind']!='concept':continue
            clusters={membership[b] for b in self.graph[n]}|{membership[n]}
            if len(clusters)<2:continue
            paths=self.weighted_paths(origin,n,1)
            if not paths:continue
            rec=self.explain_path(paths[0]);rec['bridge']={'communities':sorted(clusters),'betweenness':self.betweenness[n]}
            rec['explanation']=f'This concept connects {len(clusters)} detected communities; weighted betweenness is {self.betweenness[n]:.4f}. '+rec['explanation']
            candidates.append(rec)
        return sorted(candidates,key=lambda r:(-r['bridge']['betweenness'],-r['score'],r['target']))[:limit]

    def serendipity(self,origin,limit=5,radius=1,exclude=None):
        self.require(origin)
        distances=nx.single_source_shortest_path_length(self.graph,origin,cutoff=self.config.max_hops)
        ppr=self.personalized_pagerank(origin)
        candidates=[]
        for target in sorted(distances,key=lambda n:(-ppr[n],n))[:100]:
            if target in (exclude or set()):continue
            if distances[target]<=radius or self.graph.nodes[target]['kind']!='concept':continue
            if not (set(self.graph.nodes[target]['disciplines'])-set(self.graph.nodes[origin]['disciplines'])):continue
            paths=self.weighted_paths(origin,target,1)
            if not paths:continue
            rec=self.explain_path(paths[0]);rec['personalized_pagerank']=ppr[target]
            rec['explanation']='Outside your immediate neighborhood, reachable through the displayed path, and tagged with a new discipline. '+rec['explanation']
            candidates.append(rec)
        return sorted(candidates,key=lambda r:(-r['score'],-r['signals']['unexpectedness'],r['target']))[:limit]
