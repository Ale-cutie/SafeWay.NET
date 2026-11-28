import React from 'react';

import {
  Platform,
  View,
  Text,
  ActivityIndicator,
} from 'react-native';

import {
  NavigationContainer,
} from '@react-navigation/native';

import {
  createNativeStackNavigator,
} from '@react-navigation/native-stack';

import {
  AppProvider,
  useApp,
} from './src/app-context';

import Home from './src/screens/Home';
import Auth from './src/screens/Auth';
import Plans from './src/screens/Plans';
import Payment from './src/screens/Payment';
import Dashboard from './src/screens/Dashboard';
import Predictions from './src/screens/Predictions';
import Gps from './src/screens/Gps';
import GpsRoute from './src/screens/GpsRoute';
import Account from './src/screens/Account';
import Chat from './src/screens/Chat';

import { C } from './src/theme';

const Stack = createNativeStackNavigator();


function AppNavigation() {
  const {
    user,
    authLoading,
    newAccount,
  } = useApp();

  if (authLoading) {
    return (
      <View
        style={{
          flex: 1,
          backgroundColor: C.bg,
          justifyContent: 'center',
          alignItems: 'center',
        }}
      >
        <ActivityIndicator
          size="large"
          color={C.dark}
        />

        <Text
          style={{
            color: C.dark,
            marginTop: 15,
            fontSize: 16,
          }}
        >
          Loading SafeWay.NET...
        </Text>
      </View>
    );
  }

  return (
    <NavigationContainer>

      {user ? (

        <Stack.Navigator
          key={`authenticated-${user.uid}`}
          initialRouteName={
            newAccount ? 'Plans' : 'Dashboard'
          }
          screenOptions={{
            headerShown: false,
            animation: 'slide_from_right',
          }}
        >

          <Stack.Screen
            name="Plans"
            component={Plans}
          />

          <Stack.Screen
            name="Payment"
            component={Payment}
          />

          <Stack.Screen
            name="Dashboard"
            component={Dashboard}
            options={{ gestureEnabled: false }}
          />

          <Stack.Screen
            name="Predictions"
            component={Predictions}
          />

          <Stack.Screen
            name="Gps"
            component={Gps}
          />

          <Stack.Screen
            name="GpsRoute"
            component={GpsRoute}
            options={{ animation: 'fade' }}
          />

          <Stack.Screen
            name="Account"
            component={Account}
          />

          <Stack.Screen
            name="Chat"
            component={Chat}
          />

        </Stack.Navigator>

      ) : (

        <Stack.Navigator
          key="unauthenticated"
          initialRouteName="Home"
          screenOptions={{
            headerShown: false,
            animation: 'slide_from_right',
          }}
        >

          <Stack.Screen
            name="Home"
            component={Home}
          />

          <Stack.Screen
            name="Auth"
            component={Auth}
          />

        </Stack.Navigator>

      )}

    </NavigationContainer>
  );
}


export default function App() {
  if (Platform.OS === 'web') {
    return (
      <View
        style={{
          flex: 1,
          justifyContent: 'center',
          padding: 30,
        }}
      >
        <Text
          style={{
            fontSize: 18,
            textAlign: 'center',
          }}
        >
          SafeWay.NET este o aplicație mobilă.
          Deschide-o cu Expo Go pe telefon.
        </Text>
      </View>
    );
  }

  return (
    <AppProvider>
      <AppNavigation />
    </AppProvider>
  );
}