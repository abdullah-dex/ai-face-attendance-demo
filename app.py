from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
import numpy as np
import os, csv, io
from datetime import datetime

from supabase import create_client
SUPABASE_URL = "YOUR_SUPABASE_URL"
SUPABASE_KEY = "YOUR_SUPABASE_SERVICE_KEY"  # <-- SECRET, not publishable
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

ADMIN_PASSWORD = "CHANGE_ME_ADMIN_PASSWORD"  # change this

from fastapi import Header, HTTPException

def check_admin(x_admin_password: str = Header(None)):
    if x_admin_password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Wrong admin password")

# Threshold: Euclidean distance on normalized embeddings
# <0.40 = Very sure, 0.40-0.60 = Sure, >0.60 = Unknown
THRESHOLD = 0.60
REVIEW_THRESHOLD = 0.45  # 0.45-0.60 = Low confidence, flag for manual review

@app.get("/")
async def home():
    return FileResponse("index.html")

@app.post("/save")
async def save_user(data: dict):
    try:
        user_id = data.get("user_id", "").strip()
        if not user_id: return {"success": False, "message": "Name is empty"}
        if len(data.get("embeddings", [])) != 10: return {"success": False, "message": "Need 10 photos"}
        embeddings = np.array(data["embeddings"])
        avg = np.mean(embeddings, axis=0); avg = avg / np.linalg.norm(avg)
        supabase.table("face_samples").delete().eq("user_id", user_id).execute()
        supabase.table("persons").upsert({"user_id": user_id, "user_name": data["user_name"], "avg_embedding": avg.tolist(), "num_photos": len(embeddings)}).execute()
        samples = [{"user_id": user_id, "photo_number": i+1, "embedding": emb.tolist()} for i, emb in enumerate(embeddings)]
        supabase.table("face_samples").insert(samples).execute()
        return {"success": True, "message": f"Saved! {user_id}"}
    except Exception as e:
        return {"success": False, "message": f"Save failed: {str(e)}"}

@app.post("/recognize")
async def recognize(data: dict):
    try:
        emb = np.array(data["embedding"], dtype=float)
        emb = emb / np.linalg.norm(emb)
        course = data.get("course", "AI-BSCS5")
        # Liveness 1 + 2 passed from frontend: blink + motion
        if not data.get("liveness_passed"):
            return {"success": False, "message": "Liveness FAILED - Blink / Move head, no photo spoof allowed", "status": "SPOOF"}

        res = supabase.table("persons").select("user_id,user_name,avg_embedding").execute()
        persons = res.data or []
        if not persons:
            return {"success": False, "message": "No enrolled students", "status": "UNKNOWN"}

        best_id, best_name, best_dist = None, None, 999
        for p in persons:
            avg = np.array(p["avg_embedding"], dtype=float)
            dist = float(np.linalg.norm(emb - avg))  # Euclidean distance
            if dist < best_dist:
                best_dist, best_id, best_name = dist, p["user_id"], p["user_name"]

        if best_dist > THRESHOLD:
            return {"success": False, "message": f"Unknown person - No match (closest distance {best_dist:.2f} > {THRESHOLD})", "status": "UNKNOWN", "distance": best_dist}

        # Avoid duplicate: same person + same course + today
        today = datetime.now().strftime("%Y-%m-%d")
        existing = supabase.table("attendance").select("*").eq("user_id", best_id).eq("course", course).eq("date", today).execute()
        if existing.data:
            return {"success": True, "message": f"Already marked today: {best_name}", "status": "DUPLICATE", "user_id": best_id, "distance": best_dist}

        needs_review = best_dist > REVIEW_THRESHOLD
        supabase.table("attendance").insert({"user_id": best_id, "user_name": best_name, "course": course, "confidence": round(float(1-best_dist), 3), "distance": round(best_dist, 3), "status": "NEEDS_REVIEW" if needs_review else "PRESENT", "date": today}).execute()

        if needs_review:
            return {"success": True, "message": f"Marked {best_name} but LOW CONFIDENCE ({best_dist:.2f}) - Flagged for teacher review", "status": "NEEDS_REVIEW", "user_id": best_id, "distance": best_dist}
        return {"success": True, "message": f"✅ Present: {best_name} (distance {best_dist:.2f})", "status": "PRESENT", "user_id": best_id, "distance": best_dist}
    except Exception as e:
        return {"success": False, "message": f"Recognize failed: {str(e)}", "status": "ERROR"}

@app.get("/attendance")
async def get_attendance(x_admin_password: str = Header(None)):
    check_admin(x_admin_password)
    res = supabase.table("attendance").select("*").order("created_at", desc=True).limit(100).execute()
    return {"data": res.data or []}
@app.get("/export")
async def export_csv(x_admin_password: str = Header(None)):
    check_admin(x_admin_password)
    res = supabase.table("attendance").select("*").order("created_at", desc=True).execute()
    out = io.StringIO(); w = csv.DictWriter(out, fieldnames=["user_id","user_name","course","date","confidence","distance","status","created_at"]); w.writeheader()
    for r in (res.data or []): w.writerow({k: r.get(k,"") for k in w.fieldnames})
    return PlainTextResponse(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=attendance.csv"})
@app.post("/delete_user")
async def delete_user(data: dict, x_admin_password: str = Header(None)):
    check_admin(x_admin_password)
    uid = data.get("user_id","").strip()
    supabase.table("face_samples").delete().eq("user_id", uid).execute()
    supabase.table("attendance").delete().eq("user_id", uid).execute()
    supabase.table("persons").delete().eq("user_id", uid).execute()
    return {"success": True, "message": f"Deleted {uid} from all tables"}
