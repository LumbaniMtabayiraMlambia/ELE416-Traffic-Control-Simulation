import argparse
import pandas as pd
import matplotlib.pyplot as plt
import os

parser = argparse.ArgumentParser(description="Plot metrics CSV")
parser.add_argument("--input", default="metrics.csv", help="CSV file with metrics")
parser.add_argument("--out", default="metrics.png", help="Output PNG file")
args = parser.parse_args()

if not os.path.exists(args.input):
	print(f"Input file {args.input} not found")
	exit(1)

df = pd.read_csv(args.input)
if "avg_wait" in df.columns:
	y = "avg_wait"
elif "waiting_time" in df.columns:
	y = "waiting_time"
else:
	# pick total_wait as fallback
	y = "total_wait" if "total_wait" in df.columns else df.columns[1]

plt.figure()
plt.plot(df["step"], df[y], label=y)
plt.xlabel("Time Step")
plt.ylabel(y)
plt.legend()
plt.title(f"{os.path.basename(args.input)}: {y} over time")
plt.tight_layout()
plt.savefig(args.out)
print(f"Saved plot to {args.out}")