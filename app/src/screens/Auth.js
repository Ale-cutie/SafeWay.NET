import React, { useState } from 'react';
import { Text } from 'react-native';
import { Screen, Btn, Card, Field, s } from '../theme';
import { useApp } from '../app-context';
// 2 - Log in / Sign up. Sign up -> Plans (3); Log in -> Dashboard (5)
export default function Auth({ navigation, route }) {
  const [signup, setSignup] = useState(route.params?.mode === 'signup');
  const [name, setName] = useState(''); const [pw, setPw] = useState('');
  const { setUser } = useApp();
  const go = () => {
    setUser({ name: name.trim() || 'Organizație Demo' });
    navigation.reset({ index: 0, routes: [{ name: signup ? 'Plans' : 'Dashboard' }] });
  };
  return (
    <Screen nav={navigation} title={signup ? 'Creează cont' : 'Log in'}>
      <Card style={{ marginTop: 30 }}>
        <Text style={s.label}>Nume / organizație</Text>
        <Field value={name} onChangeText={setName} placeholder="ex. Crucea Roșie – filiala X" />
        <Text style={s.label}>Parolă</Text>
        <Field value={pw} onChangeText={setPw} secureTextEntry placeholder="••••••••" />
      </Card>
      <Btn title={signup ? 'Sign up' : 'Log in'} onPress={go} />
      <Text onPress={() => setSignup(!signup)} style={{ textAlign: 'center', color: '#1B4960', marginTop: 6 }}>
        {signup ? 'Ai deja cont? Log in' : 'Nu ai cont? Sign up'}
      </Text>
    </Screen>
  );
}
