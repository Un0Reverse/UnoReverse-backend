"""Modulul M9: Sistem de ticketing pentru raportarea problemelor catre admin."""

from datetime import datetime
from flask import flash, redirect, render_template, request, url_for
from backend import db
from backend.auth import get_current_user, login_required, role_required
from backend.notifications import add_notification, notify_admins


def create_ticket(user_id, category, subject, message):
    """Creeaza un tichet nou de suport si notifica administratorii."""
    clean_subj = (subject or "").strip()
    clean_msg = (message or "").strip()
    if not clean_subj or not clean_msg:
        return False, "Subiectul și descrierea problemei sunt obligatorii."
    code = f"T-{datetime.now().strftime('%H%M%S')}"
    db.execute(
        "INSERT INTO tickets (code, user_id, category, subject, message, status) "
        "VALUES (?, ?, ?, ?, ?, 'open');",
        (code, user_id, category or "Altele", clean_subj, clean_msg),
    )
    notify_admins(
        "tichet_nou",
        f"Tichet nou {code}",
        f"[{category}] {clean_subj}",
    )
    return True, f"Tichetul {code} a fost trimis către administrator."


def get_user_tickets(user_id):
    """Returneaza tichetele create de utilizatorul curent."""
    return db.query_all(
        "SELECT * FROM tickets WHERE user_id = ? ORDER BY created_at DESC;",
        (user_id,),
    )


def get_all_tickets(status_filter="toate"):
    """Returneaza toate tichetele pentru panoul de administrare."""
    sql = (
        "SELECT t.*, u.name AS user_name, u.email AS user_email, u.role AS user_role "
        "FROM tickets t JOIN users u ON u.id = t.user_id "
    )
    params = []
    if status_filter in ("open", "in_progress", "resolved"):
        sql += "WHERE t.status = ? "
        params.append(status_filter)
    sql += "ORDER BY CASE t.status WHEN 'open' THEN 1 WHEN 'in_progress' THEN 2 ELSE 3 END, t.created_at DESC;"
    return db.query_all(sql, tuple(params))


def reply_to_ticket(ticket_id, reply_text, new_status):
    """Salveaza raspunsul administratorului si notifica utilizatorul."""
    ticket = db.query_one("SELECT * FROM tickets WHERE id = ?;", (ticket_id,))
    if not ticket:
        return False, "Tichetul nu a fost găsit."
    status = new_status if new_status in ("open", "in_progress", "resolved") else "resolved"
    clean_reply = (reply_text or "").strip()
    db.execute(
        "UPDATE tickets SET admin_reply = ?, status = ? WHERE id = ?;",
        (clean_reply, status, ticket_id),
    )
    add_notification(
        ticket["user_id"],
        "raspuns_tichet",
        f"Răspuns la tichetul {ticket['code']}",
        clean_reply or f"Statusul tichetului '{ticket['subject']}' a fost actualizat la '{status}'.",
    )
    return True, f"Răspunsul pentru tichetul {ticket['code']} a fost salvat."


def register_routes(app):
    """Inregistreaza rutele de ticketing pentru utilizatori si administrator."""
    @app.route("/tickets", methods=["GET", "POST"])
    @login_required
    def user_tickets():
        user = get_current_user()
        if request.method == "POST":
            ok, msg = create_ticket(
                user["id"],
                request.form.get("category"),
                request.form.get("subject"),
                request.form.get("message"),
            )
            flash(msg, "success" if ok else "error")
            if ok:
                return redirect(url_for("user_tickets"))
        return render_template(
            "tickets.html",
            active_nav="tichete",
            tickets=get_user_tickets(user["id"]),
        )

    @app.route("/admin/tickets")
    @login_required
    @role_required("admin")
    def admin_tickets():
        status_filter = request.args.get("status", "toate")
        return render_template(
            "admin_tickets.html",
            active_nav="admin",
            admin_tab="tichete",
            tickets=get_all_tickets(status_filter),
            selected_status=status_filter,
        )

    @app.route("/admin/tickets/<int:ticket_id>/reply", methods=["POST"])
    @login_required
    @role_required("admin")
    def admin_reply_ticket(ticket_id):
        ok, msg = reply_to_ticket(
            ticket_id,
            request.form.get("admin_reply"),
            request.form.get("status"),
        )
        flash(msg, "success" if ok else "error")
        return redirect(url_for("admin_tickets"))