import unittest
from part2.agent import schema,valid_action,final_guard
class GuardTests(unittest.TestCase):
    def setUp(self):
        self.o={'EV-a-O1':{'feature':'dst_port','value':21}}
        self.e={'EV-a-E1':{'target':'probe','feature':'dst_port','value':.03},'EV-a-E2':{'target':'bruteforce','feature':'dst_port','value':.05}}
        self.k={'EV-a-K1':{'topic':'bruteforce'}}
        self.d={'prediction':'probe','runner_up':'bruteforce','margin':.1}
        self.a={'action':'finish:bruteforce','observation':'EV-a-O1','attribution':'EV-a-E2','knowledge':'EV-a-K1'}
    def test_valid_alternative(self):self.assertIsNone(final_guard(self.a,self.o,self.e,self.k,self.d))
    def test_wrong_target(self):self.assertIsNotNone(final_guard({**self.a,'attribution':'EV-a-E1'},self.o,self.e,self.k,self.d))
    def test_wrong_case(self):self.assertIsNotNone(final_guard({**self.a,'observation':'EV-b-O1'},self.o,self.e,self.k,self.d))
    def test_large_margin(self):self.assertIsNotNone(final_guard(self.a,self.o,self.e,self.k,{**self.d,'margin':.8}))
    def test_abstention(self):self.assertIsNone(final_guard({**self.a,'action':'finish:insufficient','attribution':'EV-a-E1'},self.o,self.e,self.k,self.d))
    def test_unknown_action(self):
        s=schema(['inspect'],self.o,self.e,self.k)
        self.assertFalse(valid_action({**self.a,'action':'shell:cat .env'},s))
    def test_malformed(self):self.assertFalse(valid_action([],schema(['inspect'],{}, {}, {})))
    def test_incomplete(self):self.assertIsNotNone(final_guard(self.a,{},self.e,self.k,self.d))
    def test_negative_alternative(self):self.assertIsNotNone(final_guard(self.a,self.o,{**self.e,'EV-a-E2':{**self.e['EV-a-E2'],'value':-.05}},self.k,self.d))
if __name__=='__main__':unittest.main()
