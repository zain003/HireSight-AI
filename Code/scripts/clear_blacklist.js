// Clear integrity blacklist flags for local testing after false TAB_SWITCH positives.
db.users.updateMany(
  { is_blacklisted: true },
  { $set: { is_blacklisted: false, blacklist_reason: null } }
);
db.profiles.updateMany(
  { is_blacklisted: true },
  { $set: { is_blacklisted: false, blacklist_reason: null } }
);
print("users blacklisted left: " + db.users.countDocuments({ is_blacklisted: true }));
print("profiles blacklisted left: " + db.profiles.countDocuments({ is_blacklisted: true }));
