import React, { useState } from 'react';

import {
  View,
  Text,
  FlatList,
  Switch,
  TouchableOpacity,
  ActivityIndicator
} from 'react-native';

import { Ionicons } from '@expo/vector-icons';

import * as Location from 'expo-location';

import { Screen, Field, C } from '../theme';

import {
  geocode,
  safeRoute,
  isValidPosition
} from '../api';

import { useApp } from '../app-context';


export default function GpsRoute({ navigation }) {

  const {
    pos,
    setPos,
    setRoute,
    setDestination
  } = useApp();

  const [q, setQ] = useState('');
  const [res, setRes] = useState([]);
  const [includePredictions, setIncludePredictions] = useState(false);

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');


  const search = async () => {

    if (busy) return;

    if (q.trim().length < 2) {
      setErr('Introdu cel puțin 2 caractere sau coordonate (lat, lon).');
      return;
    }

    setBusy(true);
    setErr('');

    try {
      const results = await geocode(q);
      setRes(results);

      if (results.length === 0) {
        setErr('Nu au fost găsite locații.');
      }
    } catch (error) {
      setErr(error.message || 'Căutarea a eșuat. Verifică conexiunea.');
    } finally {
      setBusy(false);
    }

  };


  const getCurrentGPS = async () => {

    if (isValidPosition(pos)) {
      return pos;
    }

    const permission =
      await Location.requestForegroundPermissionsAsync();

    if (permission.status !== 'granted') {
      throw new Error('Permisiunea pentru locație a fost refuzată.');
    }

    const enabled =
      await Location.hasServicesEnabledAsync();

    if (!enabled) {
      throw new Error('Activează GPS-ul pe dispozitiv.');
    }

    const location =
      await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.High
      });

    const position = {
      lat: location.coords.latitude,
      lon: location.coords.longitude,
      accuracy: location.coords.accuracy,
      speed: location.coords.speed,
      heading: location.coords.heading,
      timestamp: location.timestamp
    };

    if (!isValidPosition(position)) {
      throw new Error('Precizia GPS este insuficientă.');
    }

    setPos(position);
    return position;

  };


  const pick = async (item) => {

    if (busy) return;

    setBusy(true);
    setErr('');

    try {
      const origin = await getCurrentGPS();

      const result = await safeRoute(
        origin,
        item,
        { includePredictions }
      );

      setDestination({
        name: item.short_name || item.name,
        fullName: item.name,
        lat: item.lat,
        lon: item.lon,
        includePredictions
      });

      setRoute(result);
      navigation.goBack();

    } catch (error) {
      console.error('Routing error:', error);
      setErr(error.message || 'Nu s-a putut calcula ruta.');
    } finally {
      setBusy(false);
    }

  };


  return (

    <Screen
      nav={navigation}
      title="Destinație"
    >

      <Field
        autoFocus
        value={q}
        onChangeText={setQ}
        onSubmitEditing={search}
        returnKeyType="search"
        placeholder="Adresă, oraș sau coordonate (45.75, 21.23)"
      />


      <View
        style={{
          flexDirection: 'row',
          alignItems: 'center',
          justifyContent: 'space-between',
          backgroundColor: '#fff',
          paddingHorizontal: 14,
          paddingVertical: 10,
          borderRadius: 12,
          marginTop: 6,
          borderWidth: 1,
          borderColor: C.light
        }}
      >
        <View style={{ flex: 1, paddingRight: 10 }}>
          <Text style={{ color: C.dark, fontWeight: '700', fontSize: 13 }}>
            Evită și zonele cu risc ridicat
          </Text>
          <Text style={{ color: C.mid, fontSize: 11, marginTop: 2 }}>
            Include predicțiile meteo/satelit (risc ≥ 60%) la ocolire
          </Text>
        </View>
        <Switch
          value={includePredictions}
          onValueChange={setIncludePredictions}
          trackColor={{ false: C.light, true: C.dark }}
          thumbColor="#fff"
        />
      </View>


      <TouchableOpacity
        disabled={busy}
        onPress={search}
        style={{
          backgroundColor: C.dark,
          padding: 14,
          borderRadius: 12,
          alignItems: 'center',
          marginTop: 10,
          opacity: busy ? 0.5 : 1
        }}
      >
        <Text style={{
          color: '#fff',
          fontWeight: '700'
        }}>
          Caută destinația
        </Text>
      </TouchableOpacity>


      {busy && (
        <ActivityIndicator
          color={C.dark}
          style={{ marginTop: 20 }}
        />
      )}


      {!!err && (
        <Text style={{
          color: C.danger,
          marginTop: 10,
          fontWeight: '600'
        }}>
          {err}
        </Text>
      )}


      <FlatList
        data={res}
        keyboardShouldPersistTaps="handled"
        keyExtractor={(item, index) => `${item.lat}-${item.lon}-${index}`}
        renderItem={({ item }) => (

          <TouchableOpacity
            disabled={busy}
            onPress={() => pick(item)}
            style={{
              flexDirection: 'row',
              alignItems: 'center',
              paddingVertical: 14,
              borderBottomWidth: 1,
              borderColor: C.light
            }}
          >

            <Ionicons
              name={item.type === 'coordinates' ? 'pin' : 'location'}
              size={22}
              color={C.dark}
            />

            <View style={{
              flex: 1,
              marginLeft: 12
            }}>

              <Text
                numberOfLines={2}
                style={{ color: C.text, fontWeight: '600' }}
              >
                {item.name}
              </Text>

              <Text style={{
                color: C.mid,
                fontSize: 12,
                marginTop: 4
              }}>
                {item.lat.toFixed(5)}, {item.lon.toFixed(5)}
              </Text>

            </View>

            <Ionicons
              name="navigate-outline"
              size={20}
              color={C.mid}
            />

          </TouchableOpacity>

        )}
      />

    </Screen>

  );

}
