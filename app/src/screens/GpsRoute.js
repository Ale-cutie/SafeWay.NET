import React, { useState } from 'react';

import {

  View,
  Text,
  FlatList,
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
    setRoute
  } = useApp();

  const [q, setQ] = useState('');
  const [res, setRes] = useState([]);

  const [busy, setBusy] = useState(false);

  const [err, setErr] = useState('');


  const search = async () => {

    if (busy) return;

    if (q.trim().length < 3) {

      setErr(
        'Enter at least 3 characters.'
      );

      return;

    }

    setBusy(true);
    setErr('');

    try {

      const results = await geocode(q);

      setRes(results);

      if (results.length === 0) {

        setErr('No locations found.');

      }

    } catch (error) {

      setErr(
        'Search failed. Check your connection.'
      );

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

      throw new Error(
        'Location permission denied.'
      );

    }

    const enabled =
      await Location.hasServicesEnabledAsync();

    if (!enabled) {

      throw new Error(
        'Please enable GPS.'
      );

    }

    const location =
      await Location.getCurrentPositionAsync({

        accuracy: Location.Accuracy.High

      });

    const position = {

      lat: location.coords.latitude,
      lon: location.coords.longitude,

      accuracy: location.coords.accuracy,

      timestamp: location.timestamp

    };

    if (!isValidPosition(position)) {

      throw new Error(
        'GPS accuracy is insufficient.'
      );

    }

    setPos(position);

    return position;

  };


  const pick = async (destination) => {

    if (busy) return;

    setBusy(true);
    setErr('');

    try {

      const origin = await getCurrentGPS();

      const result = await safeRoute(
        origin,
        destination
      );

      setRoute(result);

      navigation.goBack();

    } catch (error) {
      console.error('Routing error:', error);

      setErr(
        error.message || 'Unable to calculate route.'
      );
    } finally {

      setBusy(false);

    }

  };


  return (

    <Screen

      nav={navigation}

      title="Destination"

    >

      <Field

        autoFocus

        value={q}

        onChangeText={setQ}

        onSubmitEditing={search}

        returnKeyType="search"

        placeholder="Search address or city"

      />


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

          Search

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
          marginTop: 10

        }}>

          {err}

        </Text>

      )}


      <FlatList

        data={res}

        keyboardShouldPersistTaps="handled"

        keyExtractor={(_, index) => String(index)}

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

              name="location"

              size={22}

              color={C.mid}

            />

            <View style={{

              flex: 1,
              marginLeft: 12

            }}>

              <Text

                numberOfLines={2}

                style={{ color: C.text }}

              >

                {item.name}

              </Text>

              <Text style={{

                color: C.mid,
                fontSize: 12,
                marginTop: 4

              }}>

                {item.lat.toFixed(4)},
                {' '}
                {item.lon.toFixed(4)}

              </Text>

            </View>

          </TouchableOpacity>

        )}

      />

    </Screen>

  );

}