"""The Admin page (v1.40): one scrollable page of sections instead of separate Admin pages (owner, Dec 18).

    /admin              Users (add, edit, reset password, remove = deactivate; a role filter so not every account type shows at
                        once; accounts with an email first; the list scrolls in its own box), Catalog requests (the old Admin
                        Mode), Salesforce / QuickBooks, Backup and restore, Email (summary + link to the full page), Voided records.
    /users, /products/admin   show the same page, scrolled to their section (old links and the existing forms keep working:
                        their POSTs are unchanged and come back here).
    Import data and the Error log stay pages of their own.
"""
import os
from datetime import date

from flask import g, request

import auth
from auth import can, simple_page

GROUPS = [('admins', 'Admins'), ('sales', 'Sales'), ('shipping', 'Shipping'), ('tech', 'Technicians'), ('none', 'View only'),
          ('off', 'Deactivated'), ('all', 'All')]

BODY = """
<style>
  .ad-index { display: flex; gap: 6px; flex-wrap: wrap; margin: 0 0 14px; }
  .ad-index a, .ad-tabs button { padding: 6px 12px; border-radius: 8px; background: #e7f0f6; color: #245d86; font-weight: 600; text-decoration: none;
                                 border: 0; cursor: pointer; font: inherit; font-size: 14px; }
  .ad-tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 0 0 10px; }
  .ad-tabs button.on { background: #245d86; color: #ffffff; }
  .ad-sec { scroll-margin-top: 16px; }
  .ad-sec > h2 { margin: 0 0 6px; font-size: 18px; }
  .ad-scroll { max-height: 470px; overflow: auto; border: 1px solid #e3eaf0; border-radius: 10px; }
  .ad-scroll table { margin: 0; }
  .ad-scroll th { position: sticky; top: 0; background: #f6f9fb; z-index: 1; }
  .ad-scroll tr[hidden] { display: none; }
  .ad-sub { color: #697b8d; font-size: 13px; }
  .ad-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 4px 16px; }
  .ad-grid label { display: block; }
  .ad-links a { margin-right: 14px; }
</style>
<h1 style="margin-bottom:4px">Admin</h1>
<p class="muted" style="margin:0 0 12px">Everything for running the app, on one page. <b>Import data</b> and the <b>Error log</b> have pages of their own
  (sidebar, Admin group).</p>
<div class="ad-index">
  {% if can('users_manage') %}<a href="#users">Users</a>{% endif %}
  {% if can('catalog_admin') %}<a href="#catalog">Catalog requests{% if pending %} ({{ pending|length }}){% endif %}</a>{% endif %}
  <a href="#links">Salesforce &amp; QuickBooks</a>
  <a href="#backup">Backup &amp; restore</a>
  {% if can('mail_admin') %}<a href="#email">Email</a>{% endif %}
  {% if can('record_void') %}<a href="#voided">Voided records</a>{% endif %}
</div>

{% if can('users_manage') %}
<div class="panel ad-sec" id="users">
  <h2>Users</h2>
  <p class="muted" style="margin:0 0 10px">{% if two_step %}<b>Two-step sign-in is on:</b> Admin and SuperAdmin accounts get a 6-digit code by email after their
    password, so they need an email address.{% else %}<b>Two-step sign-in is off</b> ({{ two_step_why }}). Admin and SuperAdmin accounts sign in with their
    password only.{% endif %}{% if not super_admin %} Admins manage Sales, Shipping and Technician accounts; Admin and SuperAdmin accounts are managed by a SuperAdmin.{% endif %}</p>
  <div class="ad-tabs" role="tablist">
    {% for key, label in groups %}<button type="button" data-group="{{ key }}">{{ label }} ({{ counts[key] }})</button>{% endfor %}
  </div>
  <div class="ad-scroll">
    <table>
      <tr><th>Name</th><th>Email</th><th>Roles</th><th>Last sign-in</th><th></th></tr>
      {% for u in rows %}{% set urole = (u.roles or '').split(',') %}{% set locked = u.id == g.user.id or (not super_admin and ('Admin' in urole or 'SuperAdmin' in urole)) %}
        <tr data-groups="{{ u.groups }}">
          <td><b>{{ u.full_name or u.username }}</b><br><span class="ad-sub">{{ u.username }}{% if not u.active %} · deactivated{% endif %}</span></td>
          <td>{{ u.email or '—' }}</td>
          <td>{{ (u.roles or 'View only').replace(',', ', ') }}</td>
          <td class="muted" style="white-space:nowrap">{{ u.last_login_at|daytime if u.last_login_at else 'Never' }}</td>
          <td>{% if u.id == g.user.id %}<span class="muted">This is you</span>{% elif locked %}<span class="muted">SuperAdmin only</span>{% else %}
            <details><summary style="cursor:pointer;font-weight:600">Edit</summary>
              <form method="post" action="/users" style="min-width:300px;margin-top:6px"><input type="hidden" name="action" value="roles"><input type="hidden" name="user_id" value="{{ u.id }}">
                <input name="full_name" value="{{ u.full_name or '' }}" placeholder="Full name" style="margin-bottom:6px">
                <input name="email" type="email" value="{{ u.email or '' }}" placeholder="Email (optional)" maxlength="120" style="margin-bottom:6px">
                <div style="display:flex;flex-wrap:wrap;gap:4px 14px">{% for r in assignable %}<label style="display:inline-flex;align-items:center;gap:5px;font-weight:400;font-size:13px;margin:0"><input type="checkbox" name="roles" value="{{ r }}" {% if r in urole %}checked{% endif %}>{{ r }}</label>{% endfor %}</div>
                <button class="secondary" style="margin-top:6px;padding:6px 10px">Save</button></form>
              <div class="inline" style="margin-top:6px">
                <a class="btn secondary" href="/users/{{ u.id }}/reset">Reset password</a>
                <form method="post" action="/users"><input type="hidden" name="action" value="{{ 'deactivate' if u.active else 'activate' }}"><input type="hidden" name="user_id" value="{{ u.id }}"><button class="{{ 'danger' if u.active else '' }}">{{ 'Remove (deactivate)' if u.active else 'Reactivate' }}</button></form>
              </div>
            </details>{% endif %}</td>
        </tr>
      {% endfor %}
      <tr data-groups="empty" hidden><td colspan="5" class="muted">No accounts here.</td></tr>
    </table>
  </div>
  <details style="margin-top:12px" {% if focus == 'add' %}open{% endif %}>
    <summary style="cursor:pointer;font-weight:700">+ Add a user</summary>
    <form method="post" action="/users" class="ad-grid" style="margin-top:8px"><input type="hidden" name="action" value="create">
      <div><label>Username</label><input name="username" required maxlength="60"></div>
      <div><label>Full name (shown to staff)</label><input name="full_name" maxlength="120"></div>
      <div><label>Email (Admins need one for two-step sign-in)</label><input name="email" type="email" maxlength="120"></div>
      <div><label>Temporary password (at least {{ n }} characters)</label><input name="password" type="password" required minlength="{{ n }}" autocomplete="new-password"></div>
      <div style="grid-column:1/-1"><label>Roles (tick one or more)</label>
        {% for r in assignable %}<label style="display:flex;align-items:center;gap:7px;font-weight:400;font-size:14px;margin:4px 0"><input type="checkbox" name="roles" value="{{ r }}" style="width:auto"><span><b>{{ r }}</b> <span class="muted">· {{ help[r] }}</span></span></label>{% endfor %}</div>
      <div><button>Add user</button></div>
    </form>
  </details>
  <details style="margin-top:10px">
    <summary style="cursor:pointer;font-weight:700">Staff accounts file</summary>
    {% if uf.read %}<p class="muted">Read at the last start-up (Render applies a changed Secret File on the next deploy or restart). Accounts already here are never changed, except that a missing email is filled in.</p>
    <table><tr><th>Line</th><th>Username</th><th>What happened</th></tr>
    {% for r in uf.lines %}<tr><td>{{ r.label }}</td><td>{{ r.username or '—' }}</td><td{% if r.outcome.startswith('skipped') or 'ignored' in r.outcome %} style="color:#b3261e"{% endif %}>{{ r.outcome }}</td></tr>{% else %}<tr><td colspan="3" class="muted">The file has no CCM_USER_ lines.</td></tr>{% endfor %}
    </table>{% else %}<p class="muted">No staff accounts file was found at start-up{% if uf.lines %}; accounts came from environment variables{% endif %}.</p>
    {% if uf.lines %}<table><tr><th>Line</th><th>Username</th><th>What happened</th></tr>{% for r in uf.lines %}<tr><td>{{ r.label }}</td><td>{{ r.username or '—' }}</td><td>{{ r.outcome }}</td></tr>{% endfor %}</table>{% endif %}{% endif %}
  </details>
</div>
{% endif %}

{% if can('catalog_admin') %}
<div class="panel ad-sec" id="catalog">
  <h2>Catalog requests ({{ pending|length }})</h2>
  <p class="muted" style="margin:0 0 8px">New products and OEM part numbers suggested by staff (Suggest a new product). Approve or reject each one.</p>
  {% for r in pending %}<form method="post" action="/products/admin/request/{{ r.id }}" style="border-bottom:1px solid #e3eaf0;padding:10px 0"><strong>#{{ r.id }} {{ r.request_type }}</strong> — {{ r.manufacturer or '' }} {{ r.model or '' }} {{ r.part_number or '' }}<div>{{ r.notes|rich }}</div>
    <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center"><input name="product_id" placeholder="Product ID (part numbers)" type="number" style="width:190px"><input name="source_url" placeholder="OEM source URL" style="width:260px"><select name="action" style="width:auto"><option value="approve">Approve</option><option value="reject">Reject</option></select><button style="margin:0">Apply</button></div></form>
  {% else %}<p class="muted">No pending requests.</p>{% endfor %}
  <details style="margin-top:10px"><summary style="cursor:pointer;font-weight:700">Excel product import</summary>
    <p class="muted">Import requires an administrator-confirmed preview. Upload only a trusted XLSX file.</p>
    <form method="post" action="/products/admin/import/preview" enctype="multipart/form-data"><input type="file" name="file" accept=".xlsx" required><button>Preview Import</button></form>
  </details>
</div>
{% endif %}

<div class="panel ad-sec" id="links">
  <h2>Salesforce &amp; QuickBooks</h2>
  <p class="ad-links" style="margin:0 0 6px"><a href="/clients/salesforce">Link customers to Salesforce</a> <span class="muted">(Account IDs from a CSV export)</span></p>
  <p class="muted" style="margin:0">"Open in Salesforce" links: {% if sf_url %}<b>on</b> ({{ sf_url }}){% else %}off (set <code>CCM_SALESFORCE_URL</code> in Render){% endif %}.
    QuickBooks isn't connected yet (on the launch checklist: estimate and invoice numbers, linked or exported).</p>
</div>

<div class="panel ad-sec" id="backup">
  <h2>Backup &amp; restore</h2>
  <p class="ad-links" style="margin:0 0 6px"><a href="/admin/backup">Download database backup</a> <a href="/admin/import?source=db">Restore from a backup</a></p>
  <p class="muted" style="margin:0">A backup is the whole database (including password hashes): keep it somewhere safe. Restores go through Import data, which takes
    a snapshot first.</p>
</div>

{% if can('mail_admin') %}
<div class="panel ad-sec" id="email">
  <h2>Email</h2>
  <p style="margin:0 0 6px">{% if mail_ok %}<b>Set up</b> · {{ 'Live' if mail_mode == 'live' else 'Staging (staff only, [STAGING] subjects)' }}{% else %}<b style="color:#a23b3b">Not set up</b> (the four Render settings){% endif %}
    {% if mail_days is not none %} · client secret {% if mail_days < 0 %}<b style="color:#a23b3b">expired</b>{% elif mail_days <= 30 %}<b style="color:#a23b3b">expires in {{ mail_days }} days</b>{% else %}expires in {{ mail_days }} days{% endif %}{% endif %}
    · {{ mail_sent }} sent / {{ mail_failed }} failed in the last 7 days</p>
  <p class="ad-links" style="margin:0"><a href="/admin/email">Settings check, test email and sending log</a></p>
</div>
{% endif %}

{% if can('record_void') %}
<div class="panel ad-sec" id="voided">
  <h2>Voided records</h2>
  <p style="margin:0 0 6px">{% for k, n in voided %}{{ n }} {{ k }}{{ ', ' if not loop.last }}{% else %}Nothing voided.{% endfor %}</p>
  <p class="ad-links" style="margin:0"><a href="/admin/voided">Open voided records</a> <span class="muted">(un-void, or permanent delete for SuperAdmins)</span></p>
</div>
{% endif %}

{% if focus in ('users', 'catalog') %}<script>if (!location.hash) { var el = document.getElementById('{{ focus }}'); if (el) el.scrollIntoView(); }</script>{% endif %}
<script>
  (function () {
    var tabs = document.querySelectorAll('.ad-tabs button');
    if (!tabs.length) return;
    var rows = document.querySelectorAll('#users tr[data-groups]');
    function show(key) {
      var shown = 0;
      rows.forEach(function (r) {
        var g = r.dataset.groups;
        if (g === 'empty') return;
        var on = key === 'all' || (' ' + g + ' ').indexOf(' ' + key + ' ') >= 0;
        r.hidden = !on; if (on) shown++;
      });
      document.querySelector('#users tr[data-groups="empty"]').hidden = shown > 0;
      tabs.forEach(function (t) { t.classList.toggle('on', t.dataset.group === key); });
      try { localStorage.setItem('ccm-admin-users', key); } catch (e) {}
    }
    tabs.forEach(function (t) { t.addEventListener('click', function () { show(t.dataset.group); }); });
    var saved = null; try { saved = localStorage.getItem('ccm-admin-users'); } catch (e) {}
    show(saved && document.querySelector('.ad-tabs button[data-group="' + saved + '"]') ? saved : '{{ default_group }}');
  })();
</script>
"""


def groups_of(u):
    if not u['active']:
        return 'off'
    roles = set((u['roles'] or '').split(',')) - {''}
    out = []
    if roles & {'Admin', 'SuperAdmin'}: out.append('admins')
    if 'Sales' in roles: out.append('sales')
    if 'Shipping' in roles: out.append('shipping')
    if 'Technician' in roles: out.append('tech')
    return ' '.join(out) or 'none'


def register_admin_hub(app, conn):
    import mail

    def render_admin(focus=''):
        c = conn()
        try:
            super_admin = can('admins_manage')
            rows = []
            if can('users_manage'):
                rows = [dict(u, groups=groups_of(u)) for u in c.execute(
                    "SELECT * FROM users ORDER BY active DESC, CASE WHEN COALESCE(email,'')<>'' THEN 0 ELSE 1 END, username")]
            counts = {k: sum(1 for u in rows if k in u['groups'].split()) for k, _ in GROUPS}
            counts['all'] = len(rows)
            pending = c.execute("SELECT * FROM product_requests WHERE status='Pending' ORDER BY id DESC").fetchall() if can('catalog_admin') else []
            voided = []
            if can('record_void'):
                for label, table in (('stock items', 'units'), ('cores', 'core_items'), ('repair tickets', 'customer_repairs'), ('customers', 'clients')):
                    try:
                        n = c.execute(f'SELECT COUNT(*) FROM {table} WHERE voided_at IS NOT NULL').fetchone()[0]
                    except Exception:
                        n = 0
                    if n:
                        voided.append((label, n))
            mail_sent = mail_failed = 0
            if can('mail_admin'):
                for st, n in c.execute("SELECT status, COUNT(*) FROM mail_log WHERE at >= datetime('now','-7 days') GROUP BY status"):
                    if st == 'sent': mail_sent = n
                    elif st == 'failed': mail_failed = n
        finally:
            c.close()
        _, days = mail.secret_expiry()
        assignable = auth.ROLES if super_admin else [r for r in auth.ROLES if r not in auth.ADMIN_ROLES]
        default_group = next((k for k, _ in GROUPS if counts.get(k)), 'all')
        return simple_page('Admin', BODY, width=1200, rows=rows, groups=GROUPS, counts=counts, default_group=default_group,
                           super_admin=super_admin, assignable=assignable, help=auth.ROLE_HELP, n=auth.MIN_PASSWORD_LENGTH,
                           uf=auth.USERS_FILE_REPORT, two_step=auth.signin_state()[0], two_step_why=auth.signin_state()[1],
                           pending=pending, voided=voided, focus=focus, can=can, sf_url=os.environ.get('CCM_SALESFORCE_URL', ''),
                           mail_ok=mail.configured(), mail_mode=mail.mode(), mail_days=days, mail_sent=mail_sent, mail_failed=mail_failed)

    app.config['CCM_ADMIN_PAGE'] = render_admin

    @app.get('/admin')
    def admin_hub():
        return render_admin(request.args.get('focus', ''))
