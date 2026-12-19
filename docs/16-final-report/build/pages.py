import json, subprocess, sys, re
heads = json.load(open("headings.json", encoding="utf8"))
n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", sys.argv[1]], capture_output=True, text=True).stdout).group(1))
texts = [subprocess.run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), sys.argv[1], "-"], capture_output=True, text=True).stdout for i in range(1, n + 1)]
norm = lambda s: re.sub(r"\s+", " ", s).strip()
toc = [i for i in range(1, n + 1) if sum(bool(re.search(r"\.{6,}", l)) for l in texts[i - 1].splitlines()) >= 5]
pages, start = {}, (max(toc) + 1 if toc else 3)  # мазмұннан кейін іздейміз
for h in heads:
    key = norm(h)[:40]
    for i in range(start, n + 1):
        lines = [norm(l) for l in texts[i - 1].splitlines()]
        if any(l.startswith(key) for l in lines):
            pages[h] = i; start = i; break
    else:
        print("NOT FOUND", h)
json.dump(pages, open("pages.json", "w", encoding="utf8"), ensure_ascii=False)
print(len(pages), list(pages.items())[:5])
