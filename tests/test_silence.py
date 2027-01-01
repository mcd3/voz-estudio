import unittest
import numpy as np
from voz_estudio.audio import MP3Encoder


class SilenceTests(unittest.TestCase):
    def test_long_leading_silence_and_internal_pause(self):
        enc = MP3Encoder(24000)
        for _ in range(22):
            self.assertEqual(enc.encode(np.zeros(12000)), b'')
        voice = np.full(24000, 0.05)
        enc.encode(voice)
        enc.encode(np.zeros(24000))
        enc.encode(voice)
        enc.finish()
        self.assertEqual(enc.samples, 3 * 24000 + 4800)

    def test_immediate_speech(self):
        enc = MP3Encoder(24000)
        enc.encode(np.full(24000, 0.05))
        enc.finish()
        self.assertEqual(enc.samples, 24000)
