(() => {
  const SESSION_KEY = "forever-crm-session-v1";
  const permissions = {
    admin: ["leads:view-all", "leads:create", "leads:delete", "leads:assign", "leads:export", "team:view", "team:manage", "reports:view-all", "settings:manage"],
    employee: ["leads:create", "leads:export", "reports:view-own"]
  };
  let operators = [];
  let adminName = "Azizbek Aliyev";
  let currentUserId = localStorage.getItem(SESSION_KEY);

  function getAccounts() {
    return [
      { id: "admin", name: adminName, role: "admin", operatorId: null, email: "admin@foreverstudy.uz" },
      ...operators.map(operator => ({ id: `employee-${operator.id}`, name: operator.name, role: "employee", operatorId: Number(operator.id), email: `operator${operator.id}@foreverstudy.uz` }))
    ];
  }
  function getUser() { return getAccounts().find(account => account.id === currentUserId) || null; }
  function isAdmin() { return getUser()?.role === "admin"; }
  function can(permission) {
    const user = getUser();
    return Boolean(user && permissions[user.role]?.includes(permission));
  }
  function canViewLead(lead) { return Boolean(getUser() && lead && (isAdmin() || Number(lead.ownerId) === getUser().operatorId)); }
  function canEditLead(lead) { return canViewLead(lead); }
  function visibleLeads(leads) {
    const user = getUser();
    if (!user) return [];
    return isAdmin() ? [...leads] : leads.filter(lead => Number(lead.ownerId) === user.operatorId);
  }
  function refresh(nextOperators, nextAdminName) {
    operators = nextOperators.map(operator => ({ ...operator, id: Number(operator.id) }));
    adminName = nextAdminName || adminName;
    if (currentUserId && !getUser()) currentUserId = null;
  }
  function signIn(accountId) {
    const account = getAccounts().find(item => item.id === accountId);
    if (!account) return null;
    currentUserId = account.id;
    localStorage.setItem(SESSION_KEY, account.id);
    return account;
  }
  function signOut() { currentUserId = null; localStorage.removeItem(SESSION_KEY); }
  function roleLabel(role = getUser()?.role) { return role === "admin" ? "Administrator" : "Xodim"; }

  window.ForeverAuth = { getAccounts, getUser, isAdmin, can, canViewLead, canEditLead, visibleLeads, refresh, signIn, signOut, roleLabel };
})();
