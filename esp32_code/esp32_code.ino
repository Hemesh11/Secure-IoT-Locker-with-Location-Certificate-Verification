#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <TinyGPS++.h>
#include <HardwareSerial.h>
#include <ESP32Servo.h>

// ====== Wi-Fi ======
const char* ssid = "POCO M7 Pro";
const char* password = "asdfghjkl12";

// ====== Flask Server ======
const char* serverUrl = "http://10.32.208.43:5000/get_certificate";  

// ====== GPS ======
TinyGPSPlus gps;
HardwareSerial GPSSerial(2); // RX2=16, TX2=17

// ====== Servo ======
Servo myServo;
const int servoPin = 5;

// ====== Device ID ======
const char* device_id = "LOCKER_001";

// ====== Stored Certificate ======
String cert_device_id = "";
double cert_lat = 0.0, cert_lon = 0.0;
unsigned long cert_valid_until_epoch = 0;
bool cert_active = false;

unsigned long toEpoch(const String& isoTime) {
  int year, month, day, hour, minute, second;
  sscanf(isoTime.c_str(), "%d-%d-%dT%d:%d:%d", &year, &month, &day, &hour, &minute, &second);
  tm t = {0};
  t.tm_year = year - 1900;
  t.tm_mon = month - 1;
  t.tm_mday = day;
  t.tm_hour = hour;
  t.tm_min = minute;
  t.tm_sec = second;
  return mktime(&t);
}

void setup() {
  Serial.begin(115200);
  GPSSerial.begin(9600, SERIAL_8N1, 16, 17);
  myServo.attach(servoPin);

  WiFi.begin(ssid, password);
  Serial.print("Connecting to Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWi-Fi Connected!");
}

void requestCertificate(double lat, double lon) {
  if (WiFi.status() == WL_CONNECTED) {
    HTTPClient http;
    http.begin(serverUrl);
    http.addHeader("Content-Type", "application/json");

    String payload = "{\"device_id\":\"" + String(device_id) + "\",\"latitude\":" + String(lat, 6) + ",\"longitude\":" + String(lon, 6) + "}";
    int code = http.POST(payload);

    if (code > 0) {
      String response = http.getString();
      Serial.println("Server Response: " + response);

      StaticJsonDocument<512> doc;
      if (!deserializeJson(doc, response)) {
        if (doc.containsKey("signature")) {
          cert_device_id = doc["device_id"].as<String>();
          cert_lat = doc["latitude"].as<double>();
          cert_lon = doc["longitude"].as<double>();
          String valid_until = doc["valid_until"].as<String>();
          cert_valid_until_epoch = toEpoch(valid_until);
          cert_active = true;
          Serial.println("✅ Certificate received and stored");
        } else {
          Serial.println("Server Error: " + doc["error"].as<String>());
        }
      }
    } else {
      Serial.printf("HTTP error: %d\n", code);
    }
    http.end();
  }
}

void loop() {
  while (GPSSerial.available()) gps.encode(GPSSerial.read());

  if (gps.location.isUpdated()) {
    double lat = gps.location.lat();
    double lon = gps.location.lng();

    Serial.printf("Lat: %.6f | Lon: %.6f\n", lat, lon);

    unsigned long now_epoch = millis() / 1000; // approximate
    if (!cert_active || now_epoch > cert_valid_until_epoch) {
      Serial.println("Requesting new certificate...");
      requestCertificate(lat, lon);
    }

    if (cert_active) {
      double dist = TinyGPSPlus::distanceBetween(lat, lon, cert_lat, cert_lon);
      if (dist <= 50.0 && now_epoch < cert_valid_until_epoch) {
        Serial.println("✅ Inside allowed zone + certificate valid → Unlocking");
        myServo.write(90);
        delay(1000);
        myServo.write(0);
      } else if (now_epoch > cert_valid_until_epoch) {
        Serial.println("⛔ Certificate expired. Request again.");
        cert_active = false;
      } else {
        Serial.println("📍 Outside allowed zone. Stay locked.");
      }
    }
    delay(5000);
  }
}

// #include <WiFi.h>
// #include <HTTPClient.h>
// #include <ArduinoJson.h>
// #include <TinyGPS++.h>
// #include <HardwareSerial.h>
// #include <ESP32Servo.h>

// // ====== Wi-Fi ======
// const char* ssid = "POCO M7 Pro";
// const char* password = "asdfghjkl12";

// // ====== Flask Server ======
// const char* serverUrl = "http://10.129.77.43:5000/get_certificate";


// // ====== GPS ======
// TinyGPSPlus gps;
// HardwareSerial GPSSerial(2); // RX2=16, TX2=17

// // ====== Servo ======
// Servo myServo;
// const int servoPin = 5;

// // ====== Device ID ======
// const char* device_id = "LOCKER_001";

// void setup() {
//   Serial.begin(115200);
//   GPSSerial.begin(9600, SERIAL_8N1, 16, 17); // GPS baud rate, RX, TX

//   myServo.attach(servoPin);

//   // Connect Wi-Fi
//   WiFi.begin(ssid, password);
//   Serial.print("Connecting to Wi-Fi");
//   while (WiFi.status() != WL_CONNECTED) {
//     delay(500);
//     Serial.print(".");
//   }
//   Serial.println("\nWi-Fi Connected!");
// }

// void loop() {
//   // Read GPS data
//   while (GPSSerial.available() > 0) {
//     gps.encode(GPSSerial.read());
//   }

//   if (gps.location.isUpdated()) {
//     double lat = gps.location.lat();
//     double lng = gps.location.lng();
//     Serial.print("Lat: "); Serial.print(lat, 6);
//     Serial.print(" | Lng: "); Serial.println(lng, 6);

//     // Send to Flask server
//     if (WiFi.status() == WL_CONNECTED) {
//       HTTPClient http;
//       http.begin(serverUrl);
//       http.addHeader("Content-Type", "application/json");

//       // Prepare JSON
//       String jsonPayload = "{\"device_id\":\"" + String(device_id) + "\",\"latitude\":" + String(lat, 6) + ",\"longitude\":" + String(lng, 6) + "}";

//       int httpResponseCode = http.POST(jsonPayload);

//       if (httpResponseCode > 0) {
//         String response = http.getString();
//         Serial.print("Server Response: ");
//         Serial.println(response);

//         // Parse JSON
//         StaticJsonDocument<512> doc;
//         DeserializationError error = deserializeJson(doc, response);
//         if (!error) {
//           if (doc.containsKey("signature")) {
//             Serial.println("Certificate received! Rotating Servo...");
//             myServo.write(90);  // Rotate servo
//             delay(1000);
//             myServo.write(0);   // Reset servo
//           } else if (doc.containsKey("error")) {
//             Serial.print("Error from server: ");
//             Serial.println(doc["error"].as<const char*>());
//           }
//         }
//       } else {
//         Serial.print("Error in HTTP request: ");
//         Serial.println(httpResponseCode);
//       }

//       http.end();
//     }

//     delay(5000); // Wait 5s before next GPS reading
//   }
// }
