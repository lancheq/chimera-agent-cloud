"""Portable source bundle. Only normal excerpt text and source/version enter routing."""
from collections import defaultdict
from difflib import SequenceMatcher
import re
from support import digest, pin, quote_key, read

def words(text):
    return re.findall(r"[\w.]+|[<>≤≥=]|%",quote_key(text))

class SourceIndex:
    def __init__(self,path):
        self.raw=read(path)
        if self.raw.get("format")!="thesis-source-v1":
            raise ValueError("Invalid source bundle")
        ordered=self.raw["records"]
        self.row_by_id={item["id"]:item for item in ordered}
        if len(ordered)!=len(self.row_by_id):
            raise ValueError("Duplicate source IDs")
        self.groups=defaultdict(list)
        self.parents=defaultdict(list)
        self.tokens={}
        for row in ordered:
            self.groups[row["source"],row["version"]].append(row)
            self.parents[row["source"],row["version"],row["parent_id"]].append(row)
            self.tokens[row["id"]]=words(row["original_text"])

    def select(self,text,rows,minimum):
        query=words(text)
        if not query:
            return None,"EMPTY_EXCERPT"
        wordset=set(query)
        ranked=[]
        for row in rows:
            other=self.tokens[row["id"]]
            if len(wordset.intersection(other))<min(len(wordset),max(2,len(wordset)*.5)):
                continue
            m=SequenceMatcher(None,query,other,autojunk=False)
            if sum(i.size for i in m.get_matching_blocks())/len(query)>=.74 and m.ratio()>=minimum:
                ranked.append((m.ratio(),row["id"]))
        ranked.sort(reverse=True)
        if not ranked:
            return None,"SOURCE_NOT_FOUND"
        if len(ranked)>1 and ranked[0][0]-ranked[1][0]<.06:
            return None,"SOURCE_AMBIGUOUS"
        return self.row_by_id[ranked[0][1]],None

    def locate(self,row,level="L2"):
        ids=row["corpus"]
        text=row["candidate_rule"]["text"]
        hit,why=self.select(text,self.groups[ids["source"],ids["version"]],.47)
        if not hit:
            return None,why
        siblings=self.parents[hit["source"],hit["version"],hit["parent_id"]]
        if len({r["section_id"] for r in siblings})>1:
            return None,"PARENT_CROSSES_SECTION"
        return self.select(text,siblings,.62)

    def unit(self,key):
        row=self.row_by_id.get(key)
        unit=row.get("unit") if row else None
        return unit, None if unit else "NO_BOUND_UNIT"

def import_source(rows,pdf=None):
    units=read(rows)
    if pdf:
        import fitz
        with fitz.open(pdf) as doc:
            for r in units:
                unit=r.get("unit")
                if not unit:
                    continue
                proof=unit["binding"]
                page=proof["page"]-1
                haystack=words(doc[page].get_text(sort=True))
                # Running text may interleave a grade and wrapped body. Every substantive
                # line is checked against its physically witnessed page.
                for label,span in unit["spans"].items():
                    if not label.startswith("body"):
                        continue
                    if not words(span) or not set(words(span)) <= set(haystack):
                        raise ValueError(f"Source words absent from bound PDF page: {r['id']}")
                unit["proof"]={"source_pdf_sha256":pin(pdf),"validation":"page-vocabulary-and-editorial-row-binding"}
    for r in units:
        unit=r.get("unit")
        if unit:
            b=unit["binding"]
            if (b["record_id"],b["source"],b["version"],b["section"],b["parent_id"])!=(
                    r["id"],r["source"],r["version"],r["section_id"],r["parent_id"]):
                raise ValueError("Unit/index identity mismatch")
    return {"format":"thesis-source-v1","document_sha256":pin(pdf) if pdf else digest(units),"records":units}
