#include <DHT.h>
// Connect the data line to GPIO 4. Install the Adafruit DHT sensor library.
DHT sensor(4, DHT22);
void setup() {
  Serial.begin(115200);
  sensor.begin();
}
void loop() {
  delay(10000);
  float h=sensor.readHumidity(), t=sensor.readTemperature();
  if (!isnan(t) && !isnan(h)) {
    Serial.printf("{\"temperature\":%.2f,\"humidity\":%.2f}\n",t,h);
  }
}

