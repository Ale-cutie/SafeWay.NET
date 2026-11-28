import {
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  updateProfile,
  signOut,
  sendPasswordResetEmail,
} from 'firebase/auth';

import {
  doc,
  setDoc,
  getDoc,
  serverTimestamp,
} from 'firebase/firestore';

import { auth, db } from './firebase';


// Create or recover a missing user profile
export async function ensureUserProfile(user) {
  const userRef = doc(db, 'users', user.uid);
  const snapshot = await getDoc(userRef);

  if (snapshot.exists()) {
    return snapshot.data();
  }

  const profile = {
    name: user.displayName || user.email || '',
    email: user.email || '',
    createdAt: serverTimestamp(),
  };

  await setDoc(userRef, profile);

  return profile;
}


// Register a new user
export async function registerUser(name, email, password) {
  const credential = await createUserWithEmailAndPassword(
    auth,
    email.trim(),
    password
  );

  const user = credential.user;

  await updateProfile(user, {
    displayName: name.trim(),
  });

  await ensureUserProfile(user);

  return user;
}


// Log in
export async function loginUser(email, password) {
  const credential = await signInWithEmailAndPassword(
    auth,
    email.trim(),
    password
  );

  await ensureUserProfile(credential.user);

  return credential.user;
}


// Get profile
export async function getUserProfile(uid) {
  const userRef = doc(db, 'users', uid);
  const snapshot = await getDoc(userRef);

  if (!snapshot.exists()) {
    return null;
  }

  return snapshot.data();
}


// Log out
export async function logoutUser() {
  await signOut(auth);
}


// Reset password
export async function resetPassword(email) {
  await sendPasswordResetEmail(auth, email.trim());
}


// Friendly error messages
export function getAuthError(error) {
  switch (error.code) {
    case 'auth/email-already-in-use':
      return 'Există deja un cont cu această adresă de email.';

    case 'auth/invalid-email':
      return 'Adresa de email nu este validă.';

    case 'auth/weak-password':
      return 'Parola trebuie să conțină minimum 6 caractere.';

    case 'auth/user-not-found':
    case 'auth/wrong-password':
    case 'auth/invalid-credential':
      return 'Email sau parolă incorectă.';

    case 'auth/user-disabled':
      return 'Acest cont a fost dezactivat.';

    case 'auth/network-request-failed':
      return 'Verifică conexiunea la internet.';

    case 'auth/too-many-requests':
      return 'Prea multe încercări. Încearcă din nou mai târziu.';

    case 'auth/operation-not-allowed':
      return 'Autentificarea cu email și parolă nu este activată.';

    case 'permission-denied':
      return 'Accesul la baza de date nu este permis. Verifică regulile Firestore.';

    default:
      return error.message || 'A apărut o eroare.';
  }
}