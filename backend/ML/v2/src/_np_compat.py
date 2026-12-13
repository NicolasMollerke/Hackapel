import numpy as np
np.in1d = getattr(np, "in1d", np.isin)  # pysheds usa o nome antigo
