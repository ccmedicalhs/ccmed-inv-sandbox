"""v1.40 tests: the Admin page. One page with sections (Users, Catalog requests, Salesforce & QuickBooks, Backup & restore, Email,
Voided records); /users and /products/admin show the same page; Users with a role filter, accounts with an email first, add and
remove; the sidebar's Admin group is Admin, Error log, Import data.
Usage: python test140.py <app dir> <db>"""
import os, re, sys
appdir, dbfile = sys.argv[1:3]
os.environ.update(CCM_DB_PATH=dbfile, CCM_SECRET='x' * 32, CCM_SECURE_COOKIES='0', CCM_USERS_FILE=os.devnull)
for k in ('CCM_MAIL_TENANT_ID', 'CCM_MAIL_CLIENT_ID', 'CCM_MAIL_CLIENT_SECRET', 'CCM_MAIL_FROM'):
    os.environ.pop(k, None)
sys.path.insert(0, appdir); os.chdir(appdir)
import app as A, auth
import testkit as TK
TK.install(A, auth)
c = TK.conn()
for u, r, e in [('admin', 'Admin', 'admin@ccmed.example'), ('sgascoine', 'SuperAdmin', 'sa@ccmed.example'), ('sales', 'Sales', None),
                ('shipping', 'Shipping', 'ship@ccmed.example'), ('repair', 'Technician', None)]:
    try: auth.create_user(c, u, TK.PASSWORD, u.title(), roles=r)
    except ValueError: pass
    c.execute('UPDATE users SET email=?, email_asked=1 WHERE username=?', (e, u))
c.commit(); c.close()
TK.remap()
H = {'Origin': 'http://localhost'}
fails = []
def check(cond, msg):
    if not cond: fails.append(msg); print('FAIL', msg)
def login(u):
    cl = A.app.test_client(); cl.post('/login', data={'username': u, 'password': TK.PASSWORD}, headers=H); return cl
db = TK.conn()
q1 = lambda sql, *a: db.execute(sql, a).fetchone()
page = lambda cl, p: cl.get(p).get_data(as_text=True)
os.environ['CCM_TWO_STEP'] = 'off'
adm, sa, sales, ship, tech = login('admin'), login('sgascoine'), login('sales'), login('shipping'), login('repair')

# ---------------- who can open it ----------------
for who, cl, want in (('admin', adm, 200), ('superadmin', sa, 200), ('sales', sales, 403), ('shipping', ship, 403), ('tech', tech, 403)):
    check(cl.get('/admin').status_code == want, f'{who} /admin -> {want}')
html = page(adm, '/admin')
for sec in ('users', 'catalog', 'links', 'backup', 'email', 'voided'):
    check(f'id="{sec}"' in html, f'section {sec}')
check('href="/admin/import?source=db"' in html and 'href="/admin/backup"' in html and 'href="/clients/salesforce"' in html and 'href="/admin/email"' in html,
      'links to backup, restore, Salesforce, Email')
check('href="/admin/restore"' not in html, 'restores go through Import data')

# ---------------- old addresses ----------------
for path, sec in (('/users', 'users'), ('/products/admin', 'catalog')):
    h = page(adm, path)
    check('<h1 style="margin-bottom:4px">Admin</h1>' in h and f"getElementById('{sec}')" in h, f'{path} shows the Admin page at {sec}')

# ---------------- sidebar ----------------
nav = html.split('data-sec="admin"')[1].split('data-sec="account"')[0]
links = re.findall(r'<span>([^<]+)</span></a>', nav)
check(links == ['Admin', 'Error log', 'Import data'], f'Admin group: {links}')
check('data-sec="admin"' not in page(sales, '/'), 'no Admin group for Sales')

# ---------------- Users: order, groups, tabs ----------------
users = html.split('id="users"')[1].split('id="catalog"')[0]
rows = re.findall(r'<tr data-groups="([^"]+)">\s*<td><b>[^<]*</b><br><span class="ad-sub">([^<]+?)(?: · deactivated)?</span>', users)
names = [u for _, u in rows]
with_email = [n for n in names if q1('SELECT email FROM users WHERE username=?', n)['email']]
check(names[:len(with_email)] == with_email, 'accounts with an email first')
groups = dict((u, g) for g, u in rows)
check(groups.get('sales') == 'sales' and groups.get('repair') == 'tech' and 'admins' in groups.get('admin', ''), 'role groups')   # the test kit shows account labels
check(re.search(r'data-group="admins">Admins \(\d+\)', users) and 'data-group="off"' in users and 'data-group="all"' in users, 'filter buttons with counts')
check('class="ad-scroll"' in users, 'list scrolls in its own box')
check('SuperAdmin only' in users, 'an Admin cannot edit Admin accounts')

# ---------------- add and remove ----------------
r = adm.post('/users', data={'action': 'create', 'username': 'newtech', 'full_name': 'New Tech', 'password': 'a-long-temp-pass-1', 'roles': ['Technician']}, headers=H)
check(r.status_code == 302 and r.headers['Location'].endswith('/users#users') and q1("SELECT id FROM users WHERE username='newtech'"), 'user added, back to the Users section')
uid = q1("SELECT id FROM users WHERE username='newtech'")['id']
check('New Tech' in page(adm, '/admin').split('id="users"')[1], 'listed')
adm.post('/users', data={'action': 'deactivate', 'user_id': uid}, headers=H)
check(q1('SELECT active FROM users WHERE id=?', uid)[0] == 0, 'removed (deactivated)')
check(re.search(r'<tr data-groups="off">\s*<td><b>New Tech</b>', page(adm, '/admin')), 'shows under Deactivated')
r = sales.post('/users', data={'action': 'create', 'username': 'x2', 'password': 'a-long-temp-pass-1'}, headers=H)
check(r.status_code == 403 and not q1("SELECT id FROM users WHERE username='x2'"), 'Sales cannot add users')

db.close()
print('FAILS:', len(fails))
sys.exit(1 if fails else 0)
