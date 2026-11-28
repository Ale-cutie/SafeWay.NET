import React, { useState, useRef } from 'react';

import {
  Text,
  Alert,
  ScrollView,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';

import {
  Screen,
  Btn,
  Card,
  Field,
  C,
  s,
} from '../theme';

import { useApp } from '../app-context';

import {
  resetPassword,
  getAuthError,
} from '../auth-service';


export default function Auth({ navigation, route }) {
  const [signup, setSignup] = useState(
    route.params?.mode === 'signup'
  );

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [pw, setPw] = useState('');
  const [confirmPw, setConfirmPw] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const busy = useRef(false);

  const { register, login } = useApp();


  const go = async () => {
    if (busy.current) return;

    setError('');

    if (signup && !name.trim()) {
      setError('Introdu numele sau organizația.');
      return;
    }

    if (!email.trim()) {
      setError('Introdu adresa de email.');
      return;
    }

    if (!pw) {
      setError('Introdu parola.');
      return;
    }

    if (signup && pw.length < 6) {
      setError(
        'Parola trebuie să conțină minimum 6 caractere.'
      );
      return;
    }

    if (signup && pw !== confirmPw) {
      setError('Parolele nu coincid.');
      return;
    }

    busy.current = true;
    setLoading(true);

    try {
      if (signup) {
        await register(name, email, pw);
      } else {
        await login(email, pw);
      }

      // Navigation is handled automatically in App.js.

    } catch (err) {
      console.error('Authentication error:', err);
      setError(getAuthError(err));

    } finally {
      busy.current = false;
      setLoading(false);
    }
  };


  const forgotPassword = async () => {
    if (busy.current) return;

    if (!email.trim()) {
      setError(
        'Introdu adresa de email pentru resetarea parolei.'
      );
      return;
    }

    busy.current = true;
    setLoading(true);
    setError('');

    try {
      await resetPassword(email);

      Alert.alert(
        'Resetare parolă',
        'Dacă există un cont asociat acestei adrese, vei primi instrucțiuni prin email.'
      );

    } catch (err) {
      if (err.code === 'auth/user-not-found') {
        Alert.alert(
          'Resetare parolă',
          'Dacă există un cont asociat acestei adrese, vei primi instrucțiuni prin email.'
        );
      } else {
        setError(getAuthError(err));
      }

    } finally {
      busy.current = false;
      setLoading(false);
    }
  };


  const changeMode = () => {
    if (busy.current) return;

    setSignup(!signup);
    setError('');
    setPw('');
    setConfirmPw('');
  };


  return (
    <Screen
      nav={navigation}
      title={signup ? 'Creează cont' : 'Log in'}
    >
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={
          Platform.OS === 'ios' ? 'padding' : undefined
        }
      >
        <ScrollView
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          <Card style={{ marginTop: 30 }}>

            {signup && (
              <>
                <Text style={s.label}>
                  Nume / organizație
                </Text>

                <Field
                  value={name}
                  onChangeText={setName}
                  placeholder="ex. Crucea Roșie"
                  editable={!loading}
                />
              </>
            )}

            <Text style={s.label}>Email</Text>

            <Field
              value={email}
              onChangeText={setEmail}
              placeholder="email@example.com"
              keyboardType="email-address"
              autoCapitalize="none"
              autoCorrect={false}
              editable={!loading}
            />

            <Text style={s.label}>Parolă</Text>

            <Field
              value={pw}
              onChangeText={setPw}
              secureTextEntry
              autoCapitalize="none"
              placeholder="••••••••"
              editable={!loading}
            />

            {signup && (
              <>
                <Text style={s.label}>
                  Confirmă parola
                </Text>

                <Field
                  value={confirmPw}
                  onChangeText={setConfirmPw}
                  secureTextEntry
                  autoCapitalize="none"
                  placeholder="••••••••"
                  editable={!loading}
                />
              </>
            )}

          </Card>

          {!!error && (
            <Text
              style={{
                color: C.danger,
                textAlign: 'center',
                marginVertical: 10,
              }}
            >
              {error}
            </Text>
          )}

          {loading ? (
            <ActivityIndicator
              size="large"
              color={C.dark}
              style={{ marginVertical: 20 }}
            />
          ) : (
            <Btn
              title={signup ? 'Sign up' : 'Log in'}
              onPress={go}
            />
          )}

          {!signup && (
            <Text
              onPress={forgotPassword}
              style={{
                textAlign: 'center',
                color: C.dark,
                marginVertical: 10,
              }}
            >
              Ai uitat parola?
            </Text>
          )}

          <Text
            onPress={changeMode}
            style={{
              textAlign: 'center',
              color: C.dark,
              marginTop: 6,
              marginBottom: 20,
            }}
          >
            {signup
              ? 'Ai deja cont? Log in'
              : 'Nu ai cont? Sign up'}
          </Text>

        </ScrollView>
      </KeyboardAvoidingView>
    </Screen>
  );
}