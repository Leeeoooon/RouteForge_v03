import unittest

from dev.practice_gates import audit


class GateTests(unittest.TestCase):
    def setUp(self):
        self.scene=dict(markers=[dict(name=gate+'_'+side,position=[x,y,.5],heading=0)
                                 for gate,x in [('AC_AB_START',2),('AC_AB_FINISH',8)]
                                 for side,y in [('L',2),('R',-2)]])
        self.obs=[dict(elapsed_s=i*.2,world_xyz=[i,.4,0],speed_kmh=18,packet=i,
                       laps=int(i>=9),last_lap_ms=1200 if i>=9 else 0) for i in range(11)]

    def test_gate_pair_and_game_timing_are_independent(self):
        result=audit(self.obs,self.scene)
        self.assertAlmostEqual(result['continuous_gate_pairs'][0]['wall_clock_s'],1.2)
        self.assertEqual(result['game_lap_events'][0]['game_lap_ms'],1200)
        for obs in self.obs:
            obs['last_lap_ms']=0
        self.assertFalse(audit(self.obs,self.scene)['game_lap_events'])

    def test_dropout_reverse_overpass_and_teleport(self):
        self.assertFalse(audit(self.obs[:4]+self.obs[7:],self.scene)['continuous_gate_pairs'])
        for obs in self.obs:
            obs['world_xyz'][0]=10-obs['world_xyz'][0]
        self.assertFalse(audit(self.obs,self.scene)['forward_crossings'])
        for obs in self.obs:
            obs['world_xyz'][0]=10-obs['world_xyz'][0]
            obs['world_xyz'][1]=10
        self.assertFalse(audit(self.obs,self.scene)['forward_crossings'])
        self.obs[1].update(world_xyz=[12,.4,0],speed_kmh=1)
        self.obs[0]['world_xyz'][1]=.4
        self.assertFalse(audit(self.obs[:2],self.scene)['forward_crossings'])

