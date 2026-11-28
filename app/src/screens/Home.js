import React from 'react';
import { View, Text, TouchableOpacity } from 'react-native';
import { Screen, Btn, Logo, C, s } from '../theme';
export default function Home({ navigation }) {
  return (
    <Screen style={{ justifyContent: 'center' }}>
      <Logo size={38} />
      <Text style={[s.muted, { textAlign: 'center', marginVertical: 20, fontSize: 15 }]}>Rute sigure și predicții de risc pentru echipajele care ajută în criză.</Text>
      <Btn title="Începe" onPress={() => navigation.navigate('Auth', { mode: 'signup' })} />
      <TouchableOpacity onPress={() => navigation.navigate('Auth', { mode: 'login' })}>
        <Text style={{ textAlign: 'center', color: C.dark, marginTop: 8 }}>Ai deja cont? <Text style={{ fontWeight: '800' }}>Autentifică-te</Text></Text>
      </TouchableOpacity>
    </Screen>
  );
}
