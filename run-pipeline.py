import sys
from jobhunt.cli import main

if __name__ == "__main__":
    sys.exit(main(["run", "--scorer", "keyword", "--no-draft"]))
