import unittest
from email.message import Message
from email.utils import formatdate
from urllib.error import HTTPError
from ign_network import IgnRequestGate, retry_delay


def error(code, retry=None):
    headers=Message()
    if retry is not None:
        headers['Retry-After']=str(retry)
    return HTTPError('https://data.geopf.fr/', code, 'test', headers, None)


class IgnNetworkTests(unittest.TestCase):
    def setUp(self):
        self.now=100.0
        self.sleeps=[]
        self.gate=IgnRequestGate(clock=lambda:self.now, sleep=self.sleep,
                                 wall_clock=lambda:1000)

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now+=seconds

    def test_pacing(self):
        starts=[self.gate.run(lambda:self.now) for _ in range(5)]
        self.assertEqual(starts,[100,100.25,100.5,100.75,101])

    def test_retry_429(self):
        calls=[]
        def request():
            calls.append(self.now)
            if len(calls)==1:
                raise error(429,7)
            return 'ok'
        self.assertEqual(self.gate.run(request),'ok')
        self.assertEqual(calls,[100,107])

    def test_two_429s_stop(self):
        calls=[]
        def request():
            calls.append(self.now)
            raise error(429)
        with self.assertRaises(HTTPError): self.gate.run(request)
        self.assertEqual(calls,[100,105])
        self.assertEqual(self.gate.next_allowed,110)

    def test_long_retry_after_no_unbounded_wait(self):
        def request(): raise error(429,120)
        with self.assertRaises(HTTPError): self.gate.run(request)
        with self.assertRaises(RuntimeError): self.gate.run(lambda:'not called')
        self.assertEqual(self.sleeps,[])

    def test_other_error_not_retried(self):
        calls=[]
        def request():
            calls.append(self.now)
            raise error(500)
        with self.assertRaises(HTTPError): self.gate.run(request)
        self.assertEqual(calls,[100])

    def test_retry_delay(self):
        self.assertEqual(retry_delay(None),5)
        self.assertEqual(retry_delay('2'),5)
        self.assertEqual(retry_delay('10'),10)
        self.assertEqual(retry_delay(formatdate(1020,usegmt=True),lambda:1000),20)
        self.assertEqual(retry_delay('NaN'),5)


if __name__ == '__main__': unittest.main()
