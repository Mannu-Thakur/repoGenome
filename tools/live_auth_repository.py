"""Real HTTP integration scenario with a public repository and disposable local accounts.

Use only an empty isolated staging instance. No mocking, paid model calls or external
messages. Credentials are generated in memory and never written to the report.
"""
import argparse
import json
from pathlib import Path
import secrets
import time
from urllib.parse import urlsplit

import httpx


def run(origin: str, source: str, output: Path) -> None:
    if urlsplit(origin).hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Requires a local isolated staging instance")
    report: dict = {"source": source, "checks": []}

    def check(name: str, response: httpx.Response, expected: int) -> dict | list:
        report["checks"].append({"name":name,"actual":response.status_code,"expected":expected})
        output.write_text(json.dumps(report, indent=2),encoding="utf8")
        if response.status_code != expected:
            raise AssertionError(f"{name} got HTTP {response.status_code}; expected {expected}")
        return response.json()

    base = origin.rstrip("/") + "/api/v1"
    with httpx.Client(base_url=base,timeout=60) as owner, httpx.Client(base_url=base,timeout=60) as outsider:
        check("staging anonymous list",owner.get("/repositories"),401)

        def account(client: httpx.Client, label: str) -> dict:
            credentials = {"email":f"repogenome-verification-{secrets.token_hex(5)}@example.org",
                           "password":secrets.token_urlsafe(24)}
            check(label+" register",client.post("/auth/register",json={**credentials,"full_name":"RepoGenome integration verification"}),200)
            tokens=check(label+" login",client.post("/auth/login",json=credentials),200)
            client.headers["Authorization"]="Bearer "+tokens["access_token"]
            check(label+" current user",client.get("/users/me"),200)
            return tokens

        owner_tokens=account(owner,"owner")
        account(outsider,"independent account")
        organization=check("create organization",owner.post("/organizations",json={"name":"RepoGenome live verification " + secrets.token_hex(4)}),201)
        project=check("create project",owner.post("/organizations/"+organization["id"]+"/projects",json={"name":"Real repository integration"}),201)
        payload={"name":"repoGenome public source","source_type":"github","source_url":source,"project_id":project["id"]}
        response=owner.post("/repositories",json=payload)
        repo=check("connect public repository",response,200)
        rid=repo["id"]
        check("independent account project scope",outsider.get("/repositories/"+rid),403)
        check("independent account filtered list",outsider.get("/repositories"),200)
        if any(r["id"]==rid for r in outsider.get("/repositories").json()):
            raise AssertionError("Repository list includes another project's repository")
        check("unscoped create refused in staging",owner.post("/repositories",json={**payload,"project_id":None}),422)
        endpoint="/repositories/"+rid
        deadline=time.monotonic()+300
        while time.monotonic()<deadline:
            jobs=check("real job status",owner.get(endpoint+"/indexes"),200)
            if jobs and jobs[0]["status"] in ("completed","failed","cancelled"):
                report["job"]={k:jobs[0].get(k) for k in ("status","commit_sha","files_processed","symbols_extracted","graph_edges_created")}
                output.write_text(json.dumps(report,indent=2),encoding="utf8")
                if jobs[0]["status"]!="completed":raise RuntimeError("Live ingestion failed")
                break
            time.sleep(3)
        else:raise TimeoutError("Ingestion deadline exceeded")
        graph=check("owner graph",owner.get(endpoint+"/graph/summary"),200)
        assert graph["nodes"]>0 and graph["edges"]>0
        history=check("owner history",owner.get(endpoint+"/git/commits"),200)
        assert isinstance(history,list) and len(history)>0
        report["commits"]=len(history)
        check("independent account graph denied",outsider.get(endpoint+"/graph/summary"),403)
        check("independent account history denied",outsider.get(endpoint+"/git/commits"),403)
        tokens=check("rotate real refresh token",owner.post("/auth/refresh",json={"refresh_token":owner_tokens["refresh_token"]}),200)
        owner.headers["Authorization"]="Bearer "+tokens["access_token"]
        check("owner graph after refresh",owner.get(endpoint+"/graph/summary"),200)
        report["graph"]=graph
        report["complete"]=True
        output.write_text(json.dumps(report,indent=2),encoding="utf8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--origin",default="http://127.0.0.1:8001")
    parser.add_argument("--source",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run(args.origin,args.source,args.output)
