import React from 'react';
import { View, Text, TouchableOpacity, TextInput, StyleSheet } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { StatusBar } from 'expo-status-bar';
import { Ionicons } from '@expo/vector-icons';
export const C = { mid: '#6E9BB5', dark: '#1B4960', light: '#C5DDEA', bg: '#E8F1F6', white: '#fff', danger: '#C0392B', ok: '#2E8B57', text: '#16313F' };
export const shadow = { shadowColor: '#0B2A3A', shadowOpacity: 0.15, shadowRadius: 10, shadowOffset: { width: 0, height: 4 }, elevation: 4 };

export const Screen = ({ nav, title, right, children, style }) => (
  <SafeAreaView style={s.screen}>
    <StatusBar style="dark" />
    <View style={s.top}>
      {nav && nav.canGoBack() ? <TouchableOpacity onPress={() => nav.goBack()} hitSlop={12}><Ionicons name="arrow-back" size={26} color={C.dark} /></TouchableOpacity> : <View style={{ width: 26 }} />}
      <Text style={s.title}>{title || ''}</Text>
      <View style={{ width: 26 }}>{right}</View>
    </View>
    <View style={[{ flex: 1, paddingHorizontal: 20 }, style]}>{children}</View>
  </SafeAreaView>
);
export const Btn = ({ title, onPress, icon, light, style }) => (
  <TouchableOpacity activeOpacity={0.85} onPress={onPress} style={[s.btn, light && { backgroundColor: C.white }, style]}>
    {icon && <Ionicons name={icon} size={22} color={light ? C.dark : C.white} style={{ marginRight: 10 }} />}
    <Text style={[s.btnT, light && { color: C.dark }]}>{title}</Text>
  </TouchableOpacity>
);
export const Card = ({ children, style, onPress }) => {
  const P = onPress ? TouchableOpacity : View;
  return <P onPress={onPress} activeOpacity={0.9} style={[s.card, style]}>{children}</P>;
};
export const Field = (p) => <TextInput placeholderTextColor="#7C97A6" {...p} style={[s.input, p.style]} />;
export const Logo = ({ size = 40 }) => (
  <View style={{ alignItems: 'center' }}>
    <View style={s.logoIcon}><Ionicons name="shield-checkmark" size={size} color={C.white} /></View>
    <Text style={{ fontSize: size, fontWeight: '800', color: C.dark, marginTop: 14 }}>SafeWay<Text style={{ color: C.mid }}>.NET</Text></Text>
  </View>
);
export const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 20, height: 52 },
  title: { fontSize: 18, fontWeight: '700', color: C.dark },
  btn: { flexDirection: 'row', backgroundColor: C.dark, paddingVertical: 16, borderRadius: 16, marginVertical: 8, alignItems: 'center', justifyContent: 'center', ...shadow },
  btnT: { color: C.white, fontWeight: '700', fontSize: 16 },
  card: { backgroundColor: C.white, borderRadius: 20, padding: 18, marginVertical: 8, ...shadow },
  input: { backgroundColor: C.white, borderRadius: 14, paddingHorizontal: 16, paddingVertical: 14, marginVertical: 6, fontSize: 16, color: C.text, borderWidth: 1, borderColor: C.light },
  logoIcon: { width: 96, height: 96, borderRadius: 30, backgroundColor: C.dark, alignItems: 'center', justifyContent: 'center', ...shadow },
  label: { color: C.dark, fontWeight: '700', marginTop: 10 },
  muted: { color: '#5B7686' },
});
