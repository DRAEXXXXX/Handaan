import * as admin from 'firebase-admin';

/**
 * Controlled CLI provisioning script for the initial Super Admin account.
 * Not exposed as an HTTP/callable endpoint.
 *
 * Usage (after `npm run build`):
 *   node lib/scripts/provision_super_admin.js --email superadmin@handaan.ph --firstName Super --surname Admin --password YourSecurePassword123
 */
async function main() {
  const args = process.argv.slice(2);
  const getArg = (flag: string): string | undefined => {
    const idx = args.indexOf(flag);
    return idx >= 0 && idx + 1 < args.length ? args[idx + 1] : undefined;
  };

  const email = getArg('--email')?.trim().toLowerCase();
  const firstName = getArg('--firstName')?.trim() ?? 'Super';
  const surname = getArg('--surname')?.trim() ?? 'Admin';
  const password = getArg('--password');

  if (!email) {
    throw new Error('Missing required --email argument.');
  }

  if (admin.apps.length === 0) {
    admin.initializeApp();
  }

  const auth = admin.auth();
  const db = admin.firestore();

  let userRecord: admin.auth.UserRecord;
  try {
    userRecord = await auth.getUserByEmail(email);
  } catch {
    if (!password || password.length < 12) {
      throw new Error(
        'User does not exist yet. Provide --password (at least 12 characters) to provision.',
      );
    }
    userRecord = await auth.createUser({
      email,
      password,
      displayName: `${firstName} ${surname}`.trim(),
      emailVerified: true,
    });
  }

  await auth.setCustomUserClaims(userRecord.uid, {
    adminRole: 'super_admin',
  });

  await db.collection('administrators').doc(userRecord.uid).set(
    {
      uid: userRecord.uid,
      firstName,
      surname,
      email,
      role: 'super_admin',
      status: 'active',
      permissions: ['*'],
      provisionedVia: 'cli_setup',
      createdAt: admin.firestore.FieldValue.serverTimestamp(),
      updatedAt: admin.firestore.FieldValue.serverTimestamp(),
    },
    { merge: true },
  );

  console.log(`Super Admin provisioned successfully for UID: ${userRecord.uid}`);
}

main().catch((err) => {
  console.error('Provisioning failed:', err);
  process.exit(1);
});
