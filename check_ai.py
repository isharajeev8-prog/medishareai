"""Finds exactly why the AI assistant cannot use medical_device_recommender.pkl
Run in the project folder:   python check_ai.py
Copy everything it prints and send it if a step says FAILED.
"""
import os
import pickle
import sys
import traceback
import warnings

warnings.filterwarnings("ignore")
BASE = os.path.dirname(os.path.abspath(__file__))
PKL = os.path.join(BASE, "model", "medical_device_recommender.pkl")
if not os.path.exists(PKL):               # same rule as assistant.py: also accept "medical_device_recommender (1).pkl"
    import glob
    _alt = sorted(glob.glob(os.path.join(BASE, "model", "medical_device_recommender*.pkl")), key=os.path.getmtime, reverse=True)
    if _alt:
        PKL = _alt[0]
        print("NOTE: using", os.path.basename(PKL), "- please rename it to medical_device_recommender.pkl")


def step(n, text):
    print(f"\n[{n}] {text}")


def ok(msg, hint=""):
    print("    OK    ", msg)


def bad(msg, hint=""):
    print("    FAILED", msg)
    if hint:
        print("    FIX   ", hint)


step(1, "Python and packages")
print("    python", sys.version.split()[0])
for pkg in ("numpy", "pandas", "scipy", "sklearn"):
    try:
        mod = __import__(pkg)
        ok(f"{pkg} {mod.__version__}")
    except Exception as e:
        bad(f"{pkg} is not installed ({e})", "pip install numpy pandas scipy scikit-learn")

step(2, "Pickle file")
print("    looking for:", PKL)
if not os.path.exists(PKL):
    bad("file not found", "Put medical_device_recommender.pkl inside the 'model' folder (exact name).")
    for root, _, files in os.walk(BASE):
        for f in files:
            if f.endswith(".pkl"):
                print("    found a .pkl here instead:", os.path.join(root, f))
    sys.exit(1)
size = os.path.getsize(PKL)
ok(f"found, {size / 1024 / 1024:.1f} MB")
if size < 100_000:
    bad("file is very small - it may be a broken or half-copied download", "Copy the original .pkl again.")

step(3, "Loading the pickle")
try:
    with open(PKL, "rb") as f:
        bundle = pickle.load(f)
    ok("pickle loaded, type: " + type(bundle).__name__)
except Exception as e:
    traceback.print_exc()
    hint = "Install the same package versions that were used when you saved it."
    if "No module named" in str(e):
        hint = ("A package version mismatch. Check the name in the error: if it is pandas/numpy/sklearn, "
                "run  pip install -U pandas numpy scikit-learn  (or install the versions you trained with, "
                "see the notebook where you saved the file).")
    bad(str(e), hint)
    sys.exit(1)

step(4, "What is inside")
if isinstance(bundle, dict):
    print("    keys:", list(bundle.keys()))
    for k, v in bundle.items():
        shape = getattr(v, "shape", None)
        print(f"      {k!r:28} {type(v).__name__}" + (f"  shape={shape}" if shape else ""))
else:
    print("    the pickle holds a:", type(bundle).__name__)
sys.path.insert(0, BASE)
try:
    import assistant
    if isinstance(bundle, dict) and "records" in bundle:             # portable pickle made by build_recommender.py
        import pandas as pd
        df, vec, mat = pd.DataFrame(bundle["records"], columns=bundle.get("columns")), None, None
        print("    portable recommender, built on", bundle.get("built_on"))
        print("    data checks :", bundle.get("checks"))
        print("    accuracy    :", bundle.get("metrics"))
    else:
        df, vec, mat = assistant.find_parts(bundle)
except Exception as e:
    traceback.print_exc()
    bad(str(e), "Send me everything printed above.")
    sys.exit(1)
(ok if df is not None else bad)("dataframe found" if df is not None else "no dataframe found inside the pickle")
(ok if vec is not None else print)("TF-IDF vectorizer found" if vec is not None else
                                   "    (no stored vectorizer: the website builds it from the dataframe text at start-up)")
(ok if mat is not None else print)("TF-IDF matrix found" if mat is not None else
                                   "    (no stored matrix: the website builds it from the dataframe text at start-up)")
if df is None:
    print("    (no dataframe: the website will try to use a trained model from this pickle instead)")
    objs = assistant._flatten(bundle)
    for o in objs[:15]:
        print("      inside:", type(o).__name__, "- has predict" if hasattr(o, "predict") else "",
              "- has classes_" if hasattr(o, "classes_") else "")
    model = next((o for o in objs if hasattr(o, "predict")), None)
    if model is None:
        bad("there is no dataframe and no trained model in this pickle",
            "Tell me what you saved: send the lines under 'What is inside' above, or the notebook cell that saves the pickle.")
        sys.exit(1)
    ok("a trained model was found: " + type(model).__name__)
    step(5, "Skipped (no dataframe)")
    step(6, "Skipped (the website test in step 7 uses the model)")
else:
  step(5, "The dataframe")
  print("    rows:", len(df), " columns:", list(df.columns))
  for label, exact, words in (("equipment name", "Recommended_Medical_Equipment", ("equip", "device", "recommend")),
                              ("disease", "Disease", ("disease", "condition", "diagnos"))):
      c = assistant._col(df, exact, *words)
      (ok if c else bad)(f"{label} column: {c}" if c else f"no {label} column found", "" if c else "Send me the column list above.")

  step(6, "A real test question")
  try:
      import numpy as np
      from sklearn.metrics.pairwise import cosine_similarity
      if vec is None or mat is None:
          from sklearn.feature_extraction.text import TfidfVectorizer
          txt = df[assistant._col(df, "combined_text", "combined", "text") or df.columns[0]].astype(str)
          vec = TfidfVectorizer(**((bundle.get("tfidf_params") if isinstance(bundle, dict) else None) or {"stop_words": "english"})).fit(txt)
          mat = vec.transform(txt)
      dev = assistant._col(df, "Recommended_Medical_Equipment", "equip", "device", "recommend")
      for q in ("spinal cord injury", "i cannot walk after knee surgery", "difficulty breathing at night"):
          sims = cosine_similarity(vec.transform([q]), mat).ravel()
          print(f"    '{q}'  ->  {df.iloc[int(np.argmax(sims))][dev]}   (match {sims.max():.2f})")
      ok("the model works")
  except Exception as e:
      traceback.print_exc()
      bad(str(e), "Send me this error.")
      sys.exit(1)

step(7, "The website's assistant")
try:
    import assistant
    assistant.load_model()                                                   # the server does this once at start-up
    ranked, conds = assistant.predict_ex("I have a spinal cord injury")
    print("    test answer:", [(r[0], round(r[1], 2)) for r in ranked[:3]] if ranked else ranked)
    st = assistant.model_status()
    print("    status:", st)
    if st.get("source") == "model":
        ok("assistant.py is using your pickle")
    else:
        bad("assistant.py is NOT using your pickle (source = %s)" % st.get("source"),
            "Look at the lines starting with [assistant] above and send them to me.")
except Exception as e:
    traceback.print_exc()
    bad(str(e), "Send me this error.")
print("\nDone.")