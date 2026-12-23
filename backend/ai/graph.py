"""A bounded graph per request, with durable per-login state."""
import hashlib
import re
import threading
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from langgraph.checkpoint.sqlite import SqliteSaver
from agents.intent_classifier import classify_intent
from ai import model
from ai.posts import POSTS, next_field, preview_post
from ai.attendance_preview import attendance_preview
from ai.tools import READS, read_tool, subject_codes
from ai.workflows import WRITES, collect, execute, proposal
from config import settings

locks = [threading.RLock() for _ in range(64)]


class State(TypedDict, total=False):
    names: list[str]
    parts: list[str]
    offered_subjects: list[str]
    choices: list[dict]
    plan: dict
    code: str | None
    history: list[str]
    route: str


def clear(uid):
    with locks[uid % len(locks)], SqliteSaver.from_conn_string(settings.AI_CHECKPOINT_PATH) as saver:
        saver.setup()
        ids = saver.conn.execute("SELECT DISTINCT thread_id FROM checkpoints WHERE thread_id LIKE ?", (f"{uid}:%",)).fetchall()
        for row in ids:
            saver.delete_thread(row[0])


def classify(ctx, state):
    q = ctx.query.lower()
    if state.get("parts") and state.get("names", [""])[0] in POSTS:
        return state["names"]
    if q in ("confirm", "yes", "cancel", "no"):
        return ["inactive"]
    if state.get("parts"):
        return state["names"]
    if re.search(r"\b(?:create|make|post|publish|add|new|give|write)\b.*\b(assignments?|announcements?)\b", q):
        return ["create_assignment" if "assignment" in q else "create_announcement"]
    if "draft assignment" in q:
        return ["draft_assignment"]
    if "timetable" in q:
        return ["timetable"]
    if "notification" in q:
        return ["read_notifications" if "mark all" in q else "notifications"]
    if "pending" in q or "request status" in q:
        return ["pending_requests"]
    if re.search(r"\b(approve|reject|deny|grant)\b", q):
        return ["approve_request"]
    if "alert" in q and "send" in q:
        return ["send_alerts"]
    if re.search(r"\b(announce|publish announcement|create announcement|notify students that)\b", q):
        return ["create_announcement"]
    if "mail" in q:
        return ["compose_email"]
    if "certificate" in q and "form" in q:
        return ["certificate_form"]
    if "certificate" in q:
        return ["certificate"]
    if "leave" in q:
        return ["leave_request"]
    if re.search(r"\b(mark|update|set|record|change)\b", q) and re.search("attendance|absent|present|%|/", q):
        return ["update_attendance"]
    if "low attendance" in q and ctx.role == "faculty":
        return ["low_attendance"]
    reads = []
    if "attendance" in q:
        reads.append("attendance")
    if re.search(r"\b(marks|grades|results|performance|scores)\b", q):
        reads.append("performance")
    if re.search("recommend|improve|advice", q):
        reads.append("recommendation")
    if reads:
        return reads
    intent = classify_intent(q)
    if intent != "general":
        return [intent]
    if state.get("names") and state["names"][0] in READS[ctx.role] and subject_codes(ctx,q):
        return state["names"]
    return model.select(q, READS[ctx.role] - {"compose_email","draft_assignment"}) or ["general"]


def run(ctx):
    uid, q = ctx.uid, ctx.query.strip().lower()
    ctx.profile
    session = ctx.claims.get("jti") or str(ctx.claims["exp"])
    key = hashlib.sha256(f"{ctx.role}:{session}".encode()).hexdigest()
    config = {"configurable":{"thread_id":f"{uid}:{key}"}}
    result = {}

    def route(s):
        names = classify(ctx, s)
        path = "collect" if names[0] in WRITES[ctx.role] else "read"
        return {"names":names, "route":path}

    def read(s):
        names = s["names"]
        history = s.get("history", [])
        if names == ["certificate_form"] and ctx.role == "student":
            result.update(action="certificate_request",bot_message="Opening the certificate request form.")
            return {"parts":[]}
        if names == ["general"]:
            answer = model.generate("Answer a general academic question.", "\n".join(history+[ctx.query]))
            result["bot_message"] = answer or "I could not generate a Gemini answer. Try again later or type help for local academic tools."
            return {"history":(history+[ctx.query,result["bot_message"]])[-settings.AI_HISTORY_LIMIT:]}
        if not set(names) <= READS[ctx.role]:
            result["bot_message"] = "No pending confirmation." if names == ["inactive"] else "Unavailable for your role."
            return {"parts":[]}
        codes = subject_codes(ctx, q)
        code = codes[0] if len(codes)==1 else s.get("code") if re.search("that|same|what about|its ",q) else None
        choices = []
        replies = [read_tool(ctx,n,code,choices).invoke({}) for n in names]
        result.update(replies[0])
        result["bot_message"] = "\n\n".join(r["bot_message"] for r in replies)
        return {"code":code,"choices":choices}

    def gather(s):
        parts = s.get("parts",[])+[ctx.query]
        kind = s["names"][0]
        if kind in POSTS and not (kind == "create_announcement" and
                                  re.match(r"^announce that ", q) and len(parts) == 1
                                  and len(subject_codes(ctx, q)) == 1):
            parts, offered, prompt = next_field(ctx, kind, parts[:-1], s.get("offered_subjects", []))
            if prompt:
                result["bot_message"] = prompt
                return {"parts": parts, "offered_subjects": offered, "route": END}
        if kind == "update_attendance":
            from services.access import courses
            assigned = sorted(courses(ctx.db, ctx.profile), key=lambda row: row.subject_code)
            if not assigned:
                result["bot_message"] = "You have no assigned subjects. Contact your department."
                return {"parts": [], "offered_subjects": [], "route": END}
            offered = s.get("offered_subjects", []) if s.get("parts") else []
            if len(parts) > 1 and re.fullmatch(r"[0-9]{1,3}", q):
                if 1 <= int(q) <= len(offered):
                    parts[-1] = offered[int(q)-1]
                elif offered:
                    parts.pop()
            if len(subject_codes(ctx, " ".join(parts))) != 1:
                options = [f"{i}. {row.subject_name}" for i,row in enumerate(assigned, 1)]
                result["bot_message"] = "\n".join([
                    "Which subject is this for?", *options,
                    "Reply with a number or subject name, or type cancel."])
                return {"parts": parts[:1], "offered_subjects": [r.subject_code for r in assigned],
                        "route": END}
        data = collect(ctx, kind, parts, s.get("choices",[]))
        if isinstance(data,str):
            result["bot_message"] = data
            return {"parts":[] if kind in POSTS else parts,"offered_subjects":[],"route":END}
        return {"parts":parts,"offered_subjects":[],"plan":proposal(kind,data),"route":"review"}

    def review(s):
        p = s["plan"]
        if p["kind"] in POSTS and "fields" in p["payload"]:
            interrupt(preview_post(p["payload"]))
            return {"route":"apply"}
        if p["kind"] == "update_attendance":
            interrupt(attendance_preview(ctx.db, ctx.uid, p["payload"]))
            return {"route":"apply"}
        preview = "\n".join(f"{k.replace('_',' ')} — {v}" for k,v in p["payload"].items() if v is not None)
        title = p["kind"].replace("_", " ")
        if p["kind"] == "approve_request":
            title = "rejection" if p["payload"]["status"] == "rejected" else "approval"
        interrupt(f"Review {title}\n{preview}\nReply confirm or cancel.")
        return {"route":"apply"}

    def apply(s):
        result["bot_message"] = execute(ctx,s["plan"],s["parts"],s.get("choices",[]))
        return {"parts":[],"plan":{},"choices":[]}

    graph = StateGraph(State)
    for name,fn in [("route",route),("read",read),("collect",gather),("review",review),("apply",apply)]:
        graph.add_node(name,fn)
    graph.add_edge(START,"route")
    for name in ["route","collect"]:
        graph.add_conditional_edges(name,lambda s:s["route"])
    graph.add_edge("review","apply")
    for name in ["apply","read"]:
        graph.add_edge(name,END)
    with locks[uid%len(locks)], SqliteSaver.from_conn_string(settings.AI_CHECKPOINT_PATH) as saver:
        app = graph.compile(checkpointer=saver)
        snapshot = app.get_state(config)
        collecting_post = (snapshot.values.get("parts") and not snapshot.interrupts
                           and snapshot.values.get("names", [""])[0] in POSTS)
        if q == "cancel" or (q == "no" and not collecting_post) or len(snapshot.values.get("parts",[])) > 8:
            saver.delete_thread(config["configurable"]["thread_id"])
            return "cancel", {"bot_message":"Workflow cancelled."}
        incoming = {"route":"route"}
        if snapshot.next == ("apply",) and q == "confirm":
            incoming = None
        if snapshot.interrupts:
            if q != "confirm":
                plan = snapshot.values["plan"]
                if plan["kind"] == "update_attendance":
                    return plan["kind"], {"bot_message": attendance_preview(ctx.db, uid, plan["payload"])}
                return snapshot.values["names"][0], {"bot_message":snapshot.interrupts[0].value}
            incoming = Command(resume=True)
        out = app.invoke(incoming,config,durability="sync")
        if out.get("__interrupt__"):
            result["bot_message"] = out["__interrupt__"][0].value
        return out["names"][0],result
