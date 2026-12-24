import multiprocessing as mp
import ctypes
import evdev
from evdev import  UInput,InputDevice, categorize, ecodes,AbsInfo
from pyudmx import pyudmx
from time import sleep



class high_res():

    value = 0
    
    def __init__(self,value = 0):
        self.value = value & 0xFFFF


    def set_high(self,value):
        value = value & 0xFF        
        self.value = (self.value & 0xFF00) + (value << 8)

    def set_low(self,value):
        value = value & 0xFF        
        self.value = (self.value & 0x00FF) + value


    def increment(self,value):
        if self.value + value > 0xFFFF:
            self.value = 0xFFFF          
        else: 
            self.value += value             
        
    def decrement(self,value):
        if self.value - value < 0:
            self.value = 0
        else :
            self.value -= value 
            
    
    def get_high(self):
        return int(self.value) >> 8 
    
    def get_low(self):
        return int(self.value) & 0x00FF 

    def get(self):
        return int(self.value)
        


def mh_pan_tilt(dmxdev,cv, pan = 127,pan_high = 127,tilt = 127,tilt_high = 127):
     
    cv[0] = pan
    cv[1] = pan_high

    cv[2] = tilt
    cv[3] = tilt_high
   
    sent = dmxdev.send_multi_value(1, cv)

def input_process(a):
    print("Input process started")
        
    device_path = '/dev/input/event4'
    device = InputDevice(device_path)    

    print(f"Device name: {device.name}")
    print(f"Device info: {device.info}")

    for event in device.read_loop():
        if event.type == ecodes.EV_ABS:
            absevent = categorize(event)
            if absevent.event.code==1: #ABS_Y:                
                a[0]=   absevent.event.value

            if absevent.event.code==0: #ABS_Z:
                a[1]=   absevent.event.value

            if absevent.event.code==4: #ABS_RY:                
                a[2]=   absevent.event.value

            if absevent.event.code==5: #ABS_RZ:
                a[3]=   absevent.event.value
        
        if event.type == ecodes.EV_KEY:

            absevent = categorize(event)
            print(absevent) 
            if absevent.event.code==304: #BTN_SOUTH:                
                a[4]=   absevent.event.value

            if absevent.event.code==305: #BTN_EAST:
                a[5]=   absevent.event.value

            if absevent.event.code==307: #BTN_NORTH:                
                a[6]=   absevent.event.value

            if absevent.event.code==308: #BTN_WEST:
                a[7]=   absevent.event.value

            if absevent.event.code== 310: #BTN_TL:
                if absevent.event.value == 1:
                    a[8]= 1

            if absevent.event.code==311: #BTN_TR:
                if absevent.event.value == 1:
                    a[9]= 1

def dmx_process(a):
    print("DMX process started")
    dmx_tilt = 127
    dmx_pan = 127
    dmx_zoom = 0

    cv = [0 for v in range(0, 512)]
    cv[4]=127 #XY_Speed 

    light_on = False 
    effect_on = False
    red_on = False

    tilt_value = high_res()
    pan_value = high_res()

    tilt_value.set_high(127)
    pan_value.set_high(127)


    middle_position=127 
    threshold_high= middle_position + 10
    threshold_low= middle_position - 10   

    
    # Create an instance of the DMX controller and open it    
    print("Opening DMX controller...")
    dmxdev = pyudmx.uDMXDevice()
    
    # This will automagically find a single Anyma-type USB DMX controller
    dmxdev.open()
    print(dmxdev.Device)


    print("mh_pan_tilt()") 
    mh_pan_tilt(dmxdev = dmxdev,cv=cv,pan = 127,pan_high = 127,tilt = 127,tilt_high = 127)

    while (a[0] == 0 or a[1] == 0):
        sleep(0.1)

    while(True):
        ABS_Y=  a[0]
        ABS_Z=  a[1]
        ABS_RY=  a[2]
        ABS_RZ=  a[3]

        BTN_TL = a[8]
        BTN_TR = a[9]


        if ABS_Y > (threshold_high):
            None
            tilt_value.decrement(((   (ABS_Y - threshold_high) *  (ABS_Y - threshold_high))* 0.05 + 0.1))
            #tilt_value.decrement((   ABS_Y - threshold_high)*2)
   
        if ABS_Y < (threshold_low):
            None
            tilt_value.increment((( ( threshold_low - ABS_Y)*( threshold_low - ABS_Y))*0.05 + 0.1))
            #tilt_value.increment(( threshold_low - ABS_Y)*2)

        if ABS_Z > (threshold_high):
            step = ABS_Z - threshold_high
            pan_value.increment(( step * step) *0.05 + 0.1)
                         
 
        if ABS_Z < (threshold_low):
            step = threshold_low - ABS_Z
            pan_value.decrement(( step *  step )*0.05 +0.1)                

        if ABS_RY > (127+10):
            dmx_zoom = dmx_zoom + int((ABS_RY - 137)*0.2)              
            dmx_zoom = min(dmx_zoom,255)           

        if ABS_RY < (127-10):
            dmx_zoom = dmx_zoom - int((117 - ABS_RY)*0.2)
            dmx_zoom = max(dmx_zoom,0) 


        if a[8] > 0:
            a[8] = 0
            if light_on == False:
                cv[7] = 255
                #cv[9]= 180
                #cv[10]= 150
                #cv[11]= 0
                cv[12] = 255
                
                light_on = True
            
            elif light_on == True:
                cv[6] = 0
                cv[7] = 0 # Dimmer 
                cv[9]= 0 #Red     
                cv[10]= 0 #Green 
                cv[11]= 0 # Blue
                cv[12] = 0 # White
                light_on = False

        
        if False:
        #if a[9] > 0:
            a[9] = 0
            if effect_on == False:
                cv[6] = 210 # Drehung
                #cv[7] = 255
                #cv[16] = 100
                #cv[17] = 55                

                effect_on = True
            
            elif effect_on == True:
                cv[6] = 0
                #cv[7] = 0
                #cv[16] = 0
                #cv[17] = 0

                effect_on = False

        if False :
        #if a[6] > 0:
            a[6] = 0
            if red_on == False:
                cv[9] = 210
                cv[7] = 255                
                red_on = True
            
            elif red_on == True:
                cv[7] = 0
                cv[9] = 0
                red_on = False
        
        cv[5] = dmx_zoom

        mh_pan_tilt(dmxdev = dmxdev,cv=cv,pan = pan_value.get_high(),pan_high = pan_value.get_low(),tilt = tilt_value.get_high(),tilt_high = tilt_value.get_low()) 
        
        
        sleep(0.1)
 

if __name__ == '__main__':
    
    shared_array = mp.Array(ctypes.c_int, 20)


    input_availible = mp.Barrier(2)

    p_input = mp.Process(target=input_process, args=(shared_array,))
    p_dmx = mp.Process(target=dmx_process, args=(shared_array,))
    
    # 
    p_input.start()
    p_dmx.start()
    
    #  
    p_input.join()
    p_dmx.join()
  
    print(shared_array[:]) 