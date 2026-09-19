"""Behavioral regressions for the opening, seed gate, and sale scope."""
import copy
import json
import unittest
from evaluate import Attr, engine, load, HERE


class Sub30Tests(unittest.TestCase):
    def setUp(self):
        self.g=engine()
        self.m=load('submission_30','tested_sub30')
        self.env=Attr(configuration=Attr(episodeSteps=720),info={'seed':42},done=False)
        self.state=[Attr(observation=Attr(step=0),action={},status='ACTIVE',reward=0) for _ in (0,1)]
        self.g['_initialize'](self.state,self.env)

    def guarded(self, action):
        self.m._SUB30_PARENT=lambda obs,cfg:copy.deepcopy(action)
        return self.m.agent(self.state[0].observation,self.env.configuration)

    def test_shortage_preserves_one_plant(self):
        o=self.state[0].observation;f=o.farms[0]
        f['hands']=[[3,4]];o.private['inventories'].append({})
        o.private['seeds']['MELON']=1
        self.state[0].action=self.guarded({'farmer':['PLANT','MELON'],'hands':[['PLANT','MELON']],'market':[]})
        self.g['interpreter'](self.state,self.env)
        self.assertEqual(f['tiles'][4][4]['crop'],'MELON')
        self.assertIsNone(f['tiles'][4][3])

    def test_harvest_then_replant_same_tile(self):
        o=self.state[0].observation;f=o.farms[0]
        o.step=72;o.day=3
        f['hands']=[[4,4]];o.private['inventories'].append({})
        f['tiles'][4][4]=self.g['_new_plant']('WHEAT',0,24)
        f['tiles'][4][4]['yield_units']=5
        o.private['seeds']['STRAWBERRY']=1
        self.state[0].action=self.guarded({'farmer':['HARVEST'],'hands':[['PLANT','STRAWBERRY']],'market':[]})
        self.g['interpreter'](self.state,self.env)
        self.assertEqual(f['tiles'][4][4]['crop'],'STRAWBERRY')
        self.assertEqual(o.private['inventories'][0]['WHEAT'],5)

    def test_opening_can_afford_both_melons(self):
        rep=json.loads((HERE.parent/'sub29/replays/episode-110873437-replay.json').read_text())
        self.env.configuration=Attr(rep['configuration'])
        self.env.info['seed']=rep['info']['seed']
        for t in range(19):
            for s in (0,1):self.state[s].observation.step=t
            self.state[0].action=self.m.agent(copy.deepcopy(self.state[0].observation),self.env.configuration)
            self.state[1].action=copy.deepcopy(rep['steps'][t+1][1]['action'])
            self.g['interpreter'](self.state,self.env)
        f=self.state[0].observation.farms[0]
        for x,y in ((1,2),(0,4)):self.assertEqual(f['tiles'][y][x]['crop'],'MELON')

    def test_idle_deposit_sale_matches_total_available_stock(self):
        o=self.state[0].observation;o.step=400;o.day=16
        o.private['shed']['MILK']=10;o.private['inventories'][0]['MILK']=2
        action={'farmer':['PASS'],'hands':[],'market':[]}
        result=self.m._sub29_finish(o,action,{'repairs':{}})
        self.assertEqual(result['farmer'],['PLACE','MILK',2])
        self.assertEqual([x for x in result['market'] if x[:2]==['SELL','MILK']],[['SELL','MILK',12]])

    def test_sale_is_capped_to_physical_stock(self):
        o=self.state[0].observation;o.step=400;o.day=16
        o.private['shed']['MILK']=10
        result=self.m._sub29_finish(o,{'farmer':['PASS'],'hands':[],'market':[['SELL','MILK',1000]]},{'repairs':{}})
        self.assertEqual(result['market'],[['SELL','MILK',10]])

    def test_weed_blocked_substituted_goose_is_placed_and_registered(self):
        o=self.state[0].observation;f=o.farms[0]
        f['tiles'][4][4]={'kind':'WEED'}
        o.private['inventories'][0]['GOOSE']=1
        self.m._GOOSE_STATES[0]={'carrying':{0:1},'sites':set()}
        self.m._IMPL.chassis.players[0]={'route':0}
        self.m._IMPL.chassis.routes[0][100]={'farmer':['PLACE','COW'],'hands':[],'market':[]}
        state={'repairs':{}}
        commands=[]
        for t in range(100,104):
            o.step=t;o.day=t//24
            action=self.m._sub29_finish(o,{'farmer':['CARE'],'hands':[],'market':[]},state)
            commands.append(action['farmer'])
            self.state[0].action=action
            self.g['interpreter'](self.state,self.env)
        self.assertEqual(commands[:3],[['DIG'],['BUILD_COOP'],['PLACE','GOOSE']])
        self.assertEqual(f['tiles'][4][4]['animal'],'GOOSE')
        self.assertIn((4,4),self.m._GOOSE_STATES[0]['sites'])
        self.assertEqual(self.m._GOOSE_STATES[0]['carrying'][0],0)


if __name__=='__main__':unittest.main()
