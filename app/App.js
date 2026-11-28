import React from 'react';
import { Platform, View, Text } from 'react-native';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { AppProvider } from './src/app-context';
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
const Stack = createNativeStackNavigator();
export default function App() {
  if (Platform.OS === 'web') // aplicație NATIVĂ: rulează în Expo Go pe telefon, nu în browser
    return <View style={{ flex: 1, justifyContent: 'center', padding: 30 }}><Text style={{ fontSize: 18, textAlign: 'center' }}>SafeWay.NET este o aplicație mobilă. Deschide-o cu Expo Go pe telefon (scanează codul QR din `npx expo start`).</Text></View>;
  return (
    <AppProvider>
      <NavigationContainer>
        <Stack.Navigator screenOptions={{ headerShown: false, animation: 'slide_from_right' }}>
          <Stack.Screen name="Home" component={Home} />
          <Stack.Screen name="Auth" component={Auth} />
          <Stack.Screen name="Plans" component={Plans} />
          <Stack.Screen name="Payment" component={Payment} />
          <Stack.Screen name="Dashboard" component={Dashboard} options={{ gestureEnabled: false }} />
          <Stack.Screen name="Predictions" component={Predictions} />
          <Stack.Screen name="Gps" component={Gps} />
          <Stack.Screen name="GpsRoute" component={GpsRoute} options={{ animation: 'fade' }} />
          <Stack.Screen name="Account" component={Account} />
          <Stack.Screen name="Chat" component={Chat} />
        </Stack.Navigator>
      </NavigationContainer>
    </AppProvider>
  );
}