"""Modulele M7 si M8: Rapoarte grad de ocupare si administrare resurse/setari."""

from flask import flash, redirect, render_template, request, url_for
from backend import db
from backend.auth import login_required, role_required
from backend.equipment import get_categories, get_filtered_equipment
from backend.rooms import get_all_rooms


def get_rooms_occupancy():
    """Calculeaza gradul de ocupare (%) al celor 17 sali din rezervarile confirmate."""
    rooms = get_all_rooms()
    report = []
    for room in rooms:
        row = db.query_one(
            "SELECT COUNT(*) AS cnt FROM bookings "
            "WHERE resource_type = 'room' AND resource_id = ? AND status = 'confirmed';",
            (room["id"],),
        )
        pct = min(100, (row["cnt"] * 15)) if row else 0
        report.append({"name": room["name"], "percent": pct, "bookings": row["cnt"]})
    return report


def set_room_status(room_id, target_status=None):
    """Seteaza sau comuta statusul unei sali si al celor 16 statii ale sale."""
    room = db.query_one("SELECT status, name FROM rooms WHERE id = ?;", (room_id,))
    if not room:
        return
    current = (room["status"] or "").strip().lower()
    if target_status in ("disponibila", "mentenanta"):
        new_status = target_status
    else:
        new_status = "disponibila" if current == "mentenanta" else "mentenanta"
    db.execute("UPDATE rooms SET status = ? WHERE id = ?;", (new_status, room_id))
    db.execute("UPDATE stations SET status = ? WHERE room_id = ?;", (new_status, room_id))
    label = "disponibilă" if new_status == "disponibila" else "în mentenanță"
    flash(f"{room['name']} (și cele 16 stații): setată ca {label}.", "success")


def set_equipment_status(eq_id, target_status=None):
    """Seteaza sau comuta statusul unui echipament intre disponibil si mentenanta."""
    eq = db.query_one("SELECT status, name FROM equipment WHERE id = ?;", (eq_id,))
    if not eq:
        return
    current = (eq["status"] or "").strip().lower()
    if target_status in ("disponibil", "mentenanta"):
        new_status = target_status
    else:
        new_status = "disponibil" if current == "mentenanta" else "mentenanta"
    db.execute("UPDATE equipment SET status = ? WHERE id = ?;", (new_status, eq_id))
    label = "disponibil" if new_status == "disponibil" else "în mentenanță"
    flash(f"{eq['name']}: setat ca {label}.", "success")


def register_routes(app):
    """Inregistreaza rutele de raportare si administrare resurse."""
    @app.route("/admin/reports")
    @login_required
    @role_required("admin")
    def admin_reports():
        return render_template(
            "admin_reports.html",
            active_nav="admin",
            admin_tab="rapoarte",
            occupancy=get_rooms_occupancy(),
        )

    @app.route("/admin/resources")
    @login_required
    @role_required("admin")
    def admin_resources():
        expiry = db.query_one(
            "SELECT value FROM settings WHERE key = 'pending_expiry_hours';"
        )
        return render_template(
            "admin_resources.html",
            active_nav="admin",
            admin_tab="resurse",
            rooms=get_all_rooms(),
            equipment_list=get_filtered_equipment(),
            categories=get_categories(),
            expiry_hours=expiry["value"] if expiry else "48",
        )

    @app.route("/admin/resources/toggle/<res_type>/<int:res_id>", methods=["POST"])
    @login_required
    @role_required("admin")
    def toggle_resource_maintenance(res_type, res_id):
        target = request.form.get("target_status")
        if res_type == "room":
            set_room_status(res_id, target)
        elif res_type == "equipment":
            set_equipment_status(res_id, target)
        next_url = request.form.get("next") or url_for("admin_resources")
        return redirect(next_url)

    @app.route("/admin/settings", methods=["POST"])
    @login_required
    @role_required("admin")
    def update_admin_settings():
        hours = request.form.get("pending_expiry_hours", "48").strip()
        if hours.isdigit() and int(hours) > 0:
            db.execute(
                "UPDATE settings SET value = ? WHERE key = 'pending_expiry_hours';",
                (hours,),
            )
            flash(f"Termenul de expirare a fost actualizat la {hours}h.", "success")
        return redirect(url_for("admin_resources"))