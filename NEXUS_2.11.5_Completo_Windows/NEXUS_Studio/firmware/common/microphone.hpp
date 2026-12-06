#pragma once
#include <driver/i2s.h>
#include <driver/adc.h>

// Entrambe le sorgenti usano campionamento hardware e DMA su I2S0. I campioni
// arrivano in blocchi da 8 ms; l'FFT sovrapposta è unica e gira sul PC.
class Microphone {
 public:
  static constexpr size_t frames = 128;
  uint8_t mode = 0;
  uint32_t seq = 0, overruns = 0;
  uint16_t noise = 0;
  bool calibrating = false, measured = false, temporary = false;
  void calibrate(bool temporaryStream) {
    blocks=0; noiseSum=0; calibrating=true; temporary=temporaryStream; measured=false;
  }
  bool start(uint8_t wanted) {
    stop();
    if (!wanted) return true;
    i2s_config_t c{};
    c.mode = (i2s_mode_t)(I2S_MODE_MASTER|I2S_MODE_RX|(wanted==2 ? I2S_MODE_ADC_BUILT_IN : 0));
    c.sample_rate = 16000;
    c.bits_per_sample = wanted==1 ? I2S_BITS_PER_SAMPLE_32BIT : I2S_BITS_PER_SAMPLE_16BIT;
    c.channel_format = wanted==1 ? I2S_CHANNEL_FMT_RIGHT_LEFT : I2S_CHANNEL_FMT_ONLY_LEFT;
    c.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    c.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
    c.dma_buf_count = 6; c.dma_buf_len = frames; c.use_apll = false;
    if (i2s_driver_install(I2S_NUM_0, &c, 12, &events) != ESP_OK) return false;
    bool ok;
    if (wanted==1) {
      i2s_pin_config_t p{};
      p.mck_io_num = I2S_PIN_NO_CHANGE; p.bck_io_num = MIC_BCK; p.ws_io_num = MIC_WS;
      p.data_out_num = I2S_PIN_NO_CHANGE; p.data_in_num = MIC_DATA;
      ok = i2s_set_pin(I2S_NUM_0, &p)==ESP_OK;
    } else {
      // GPIO34 è ADC1_CH6 sul WROOM classico; ADC1 è utilizzabile col Wi-Fi.
      ok = adc1_config_width(ADC_WIDTH_BIT_12)==ESP_OK &&
           i2s_set_adc_mode(ADC_UNIT_1, ADC1_CHANNEL_6)==ESP_OK &&
           adc1_config_channel_atten(ADC1_CHANNEL_6, ADC_ATTEN_DB_11)==ESP_OK &&
           i2s_adc_enable(I2S_NUM_0)==ESP_OK;
    }
    if (!ok) { i2s_driver_uninstall(I2S_NUM_0); events=nullptr; return false; }
    dc = 2048; mode = wanted; return true;
  }
  void stop() {
    calibrating=false; measured=false; temporary=false;
    if (!mode) return;
    if (mode==2) i2s_adc_disable(I2S_NUM_0);
    i2s_driver_uninstall(I2S_NUM_0); events=nullptr; mode=0;
  }
  bool read(int16_t* out) {
    if (!mode) return false;
    i2s_event_t event;
    while (events && xQueueReceive(events, &event, 0)==pdTRUE)
      if (event.type == I2S_EVENT_RX_Q_OVF) { ++overruns; ++seq; }
    size_t bytes = 0;
    size_t needed = mode==1 ? sizeof(stereo) : sizeof(adc);
    void* buffer = mode==1 ? static_cast<void*>(stereo) : static_cast<void*>(adc);
    if (i2s_read(I2S_NUM_0, buffer, needed, &bytes, 0)!=ESP_OK || bytes!=needed) return false;
    for (size_t i=0; i<frames; ++i) {
      if (mode==1) out[i] = int16_t(stereo[2*i] >> 16); // slot sinistro, L/R a GND
      else {
        int32_t sample = adc[i] & 0x0fff;
        dc += (sample-dc)*0.004f;
        out[i] = int16_t((sample-int32_t(dc))*8);
      }
    }
    if(calibrating || noise) {
      float squares=0;
      for(size_t i=0;i<frames;++i) squares+=float(out[i])*out[i];
      float rms=sqrtf(squares/frames);
      if(calibrating) {
        // Scarta i primi 16 blocchi, poi misura circa 2 secondi di ambiente.
        if(++blocks>16) noiseSum+=rms;
        if(blocks==266) {
          noise=uint16_t(fminf(8192,noiseSum/250)); calibrating=false; measured=true;
        }
      } else {
        float gain=fmaxf(0,fminf(1,(rms-noise)/(noise+1)));
        for(size_t i=0;i<frames;++i) out[i]=int16_t(gain*out[i]);
      }
    }
    ++seq; return true;
  }
 private:
  QueueHandle_t events = nullptr;
  int32_t stereo[frames*2];
  uint16_t adc[frames];
  float dc = 2048;
  uint16_t blocks=0;
  float noiseSum=0;
};
