#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// Wiring (ESP32 devkit):
//   Display: VDD -> 3V3, GND -> GND, SDA -> GPIO21, SCK/SCL -> GPIO22
//   Buttons: other side of each button -> GND (internal pull-up is used)
//            UP -> GPIO13, DOWN -> GPIO14, LEFT -> GPIO26, RIGHT -> GPIO27
constexpr uint8_t PIN_UP = 13;
constexpr uint8_t PIN_DOWN = 14;
constexpr uint8_t PIN_LEFT = 26;
constexpr uint8_t PIN_RIGHT = 27;

// SSD1306 I2C address is usually 0x3C, sometimes 0x3D.
constexpr uint8_t SCREEN_ADDR = 0x3C;
constexpr uint8_t SCREEN_WIDTH = 128;
constexpr uint8_t SCREEN_HEIGHT = 64;

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

struct Button {
  const char *name;
  uint8_t pin;
  bool lastPressed;
  uint32_t presses;

  Button(const char *n, uint8_t p) : name(n), pin(p), lastPressed(false), presses(0) {}
};

Button buttons[] = {
    {"UP", PIN_UP},
    {"DOWN", PIN_DOWN},
    {"LEFT", PIN_LEFT},
    {"RIGHT", PIN_RIGHT},
};

bool screenOk = false;

void drawScreen() {
  if (!screenOk) return;

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);

  display.setCursor(0, 0);
  display.print(F("ESP32 Component Test"));
  display.drawFastHLine(0, 10, SCREEN_WIDTH, SSD1306_WHITE);

  int y = 16;
  for (auto &b : buttons) {
    bool pressed = digitalRead(b.pin) == LOW;
    display.setCursor(0, y);
    display.print(b.name);
    display.setCursor(56, y);
    if (pressed) {
      // Inverted block when the button is held down.
      display.fillRect(52, y - 1, 36, 9, SSD1306_WHITE);
      display.setTextColor(SSD1306_BLACK);
      display.setCursor(56, y);
      display.print(F("PRESS"));
      display.setTextColor(SSD1306_WHITE);
    } else {
      display.print(F("  -  "));
    }
    display.setCursor(96, y);
    display.print(b.presses);
    y += 12;
  }

  display.display();
}

void setup() {
  Serial.begin(115200);
  delay(200);

  pinMode(PIN_UP, INPUT_PULLUP);
  pinMode(PIN_DOWN, INPUT_PULLUP);
  pinMode(PIN_LEFT, INPUT_PULLUP);
  pinMode(PIN_RIGHT, INPUT_PULLUP);

  Wire.begin(21, 22);  // SDA, SCL

  // Report every I2C device found, to help diagnose display wiring.
  Serial.println(F("Scanning I2C bus..."));
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.print(F("  I2C device found at 0x"));
      Serial.println(addr, HEX);
    }
  }

  if (!display.begin(SSD1306_SWITCHCAPVCC, SCREEN_ADDR)) {
    Serial.println(F("SSD1306 init failed. Check wiring and address (0x3C/0x3D)."));
    screenOk = false;
    return;
  }
  screenOk = true;
  Serial.println(F("SSD1306 init OK."));

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 0);
  display.println(F("Display OK"));
  display.println(F("Press any button"));
  display.display();
  delay(1500);

  drawScreen();
}

void loop() {
  bool changed = false;

  for (auto &b : buttons) {
    bool pressed = digitalRead(b.pin) == LOW;
    if (pressed && !b.lastPressed) {
      b.presses++;
      changed = true;
      Serial.print(b.name);
      Serial.print(F(" pressed, total: "));
      Serial.println(b.presses);
    }
    b.lastPressed = pressed;
  }

  if (changed) drawScreen();

  if (!screenOk) {
    static uint32_t lastWarn = 0;
    if (millis() - lastWarn > 3000) {
      lastWarn = millis();
      Serial.println(F("Screen not initialized."));
    }
  }
  delay(20);
}
