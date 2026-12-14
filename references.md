# References — prior art

## Direct ancestor
- Rivest, R. L. "Chaffing and Winnowing: Confidentiality without Encryption."
  CryptoBytes, Summer 1998; online 18 March 1998.
  https://people.csail.mit.edu/rivest/pubs/Riv98a.pdf
  Key separates wheat from chaff; confidentiality without encryption.
  Our scheme applies this model to audio dynamics windows: keyed window
  selection + chaff crossings; detection possible, decoding key-bound.

## Nearest neighbor (distinguish)
- "A multi-threshold based audio steganography scheme." ScienceDirect.
  https://www.sciencedirect.com/science/article/abs/pii/S2214212615000034
  Thresholds select WHICH samples receive LSB embedding, bounding
  per-sample error. Ours differs: the threshold crossing IS the bit;
  no LSB payload.

## Surveys / taxonomy (dynamics embedding absent)
- "Audio Steganography Techniques: A Survey." Springer, 2018.
  https://www.researchgate.net/publication/320124080_Audio_Steganography_Techniques_A_Survey
  Taxonomy: LSB, parity coding, echo hiding, phase coding, spread
  spectrum, transform/compressed/coded domain. Window-dynamics /
  threshold-crossing embedding does not appear.
- "A Survey on Digital Audio Steganography Techniques Used for Secure
  Transmission of Data." IJEDR 3(4), 2015.
  https://rjwave.org/ijedr/papers/IJEDR1504034.pdf
- Arora & Anand, "Survey for Steganography on Techniques of Audio Files."
  IJCSIT 5(3), 2014, 3871-3872.
  http://www.ijcsit.com/docs/Volume%205/vol5issue03/ijcsit20140503266.pdf

## Adjacent robustness ideas
- Psychoacoustic / masking-model hiding: bits placed where codec masking
  says inaudible, surviving MP3 by design. Our weak differential mode
  survives MP3 320k by margin arithmetic instead (~1-1.5 dB ratio vs
  codec peak error), measured 8/8 + 6/6 other-artist carriers.
- Phase coding / spread spectrum: low-rate, lossy-surviving, spectrum-
  visible. Contrast capacity/audibility/detection tradeoffs in paper.

## Notes for writing
- Novelty claim (careful): keyed winnow-and-chaff over exact dynamics
  thresholds / adjacent-window peak ratios, encode-after-mastering,
  mode-follows-adversary tradeoff measured across corpus.
- Steganalysis honesty: differential strong AUC 1.000 (center hole);
  threshold strong 0.754 stealthiest. Detection != decoding.
