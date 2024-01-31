######################################
#                                    #
#     PTZ Camera Face Tracker        #
#                                    #
#     Written By Amina Kirby         #
#     akirby@berkeley.edu            #
#     510-643-5831                   #
#                                    #
#     UC Berkeley School of Law      #
#     Media Services                 #
#     June 2023                      #
#                                    #
######################################

#DESCRIPTION:
#This script is designed to intake a PTZ camera's video feed, process it through an OpenCV object detection classifier,
#and then based on where a detected face or body is located in relation to the center of the frame, send PTZ coordinate
#adjustments back to the camera via Serial. This project was initially designed to work with our Avipas PTZ cameras; however
#the same code can be modified to use with any PTZ camera that can intake serial commands.
#It is best run off of a mini Desktop(such as an Intel NUC or Mac Mini) using an HDMI -> USB capture card.

import cv2
import serial
import time as t
#import tensorflow as tf                                                                                                        #I've had plans to implement a true neural network rather than an object detection classifier- to be continued.

#Serial Initialize
ser = serial.Serial('/dev/tty.usbserial-3130', 9600)                                                                            #Set USB port used for PTZ camera communication.

#OpenCV Parameters
videoWidth = 1280
videoHeight = 720
videoWidthCenter = videoWidth/2
videoHeightCenter = videoHeight/2
centerThreshold = 100

#PTZ Camera Speed Parameters
cameraSpeedPan = 0x09
cameraSpeedTilt = 0x07

#PTZ Camera Direction Commands (Serial)                                                                                         #AVIPAS, PTZOptics cameras and likely others use these same serial commands for changing PTZ camera directions and speed.
home = [0x81, 0x01, 0x06, 0x04, 0xFF, 0x0D, 0x0A]
panRight = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x02, 0x03, 0xFF, 0x0D, 0x0A]
panLeft = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x01, 0x03, 0xFF, 0x0D, 0x0A]
tiltUp = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x03, 0x01, 0xFF, 0x0D, 0x0A]
tiltDown = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x03, 0x02, 0xFF, 0x0D, 0x0A]
upLeft = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x01, 0x01, 0xFF, 0x0D, 0x0A]
upRight = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x02, 0x01, 0xFF, 0x0D, 0x0A]
downLeft = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x01, 0x02, 0xFF, 0x0D, 0x0A]
downRight = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x02, 0x02, 0xFF, 0x0D, 0x0A]
stop = [0x81, 0x01, 0x06, 0x01, cameraSpeedPan, cameraSpeedTilt, 0x03, 0x03, 0xFF, 0x0D, 0x0A]

#PTZ Camera Direction Tokens
trackEnabled = False
panRightEnabled = False
panLeftEnabled = False
panStopEnabled = False
tiltUpEnabled = False
tiltDownEnabled = False
tiltStopEnabled = False
allStop = False

#Timers
pastTime = 0

face_cascade = cv2.CascadeClassifier('/Users/amina/Desktop/Coding/Face Detection/haarcascade_frontalface_default.xml')
body_cascade = cv2.CascadeClassifier('/Users/amina/Desktop/Coding/Face Detection/haarcascade_mcs_upperbody.xml')

camera = cv2.VideoCapture(0)                                                                                                    #Set argument for which video capture device to use.

camera.set(3,videoWidth)
camera.set(4,videoHeight)

time = 0

ser.write(home)
t.sleep(5)

#Serial Direction Logic Function
def directionChange(token1, token2, token3, testToken1, testToken2, serial1, serial2, serial3, message):
    if globals()[token1] == False:
        if testToken1 == True:
            ser.write(serial1)
        elif testToken2 == True:
            ser.write(serial2)
        else:
            ser.write(serial3)
        globals()[token3] = False
        globals()[token2] = False
        globals()[token1] = True
        print(message)

while True:
    (grabbed, Frame) = camera.read()
    
    GrayFrame = cv2.cvtColor(Frame, cv2.COLOR_BGR2GRAY)
    
    Face = face_cascade.detectMultiScale(GrayFrame, 1.1, 4, 0, (50,100))
    Body = body_cascade.detectMultiScale(GrayFrame, 1.1, 4, 0, (50,100))

    if type(Face) != tuple:                                                                                                     #Shows only the first detection if one exists.
        cv2.rectangle(Frame, (Face[0][0], Face[0][1]), (Face[0][0]+Face[0][2], Face[0][1]+Face[0][3]), (0, 255, 0), 2) 
        
        faceCenterX = Face[0][0] + (Face[0][2] / 2)
        faceCenterY = Face[0][1] + (Face[0][3] / 2)

        #print('Face Position (x,y):',faceCenterX,faceCenterY)                                                                  #Shows center coordinates of detection.

        #Logic for changing the camera's direction based on location of detected object.
        if faceCenterX - videoWidthCenter < centerThreshold and faceCenterX - videoWidthCenter > centerThreshold * -1:
            directionChange("panStopEnabled", "panRightEnabled", "panLeftEnabled", tiltDownEnabled, tiltUpEnabled, tiltDown, tiltUp, stop, 'Pan stopped')
        elif faceCenterX - videoWidthCenter > centerThreshold:
            directionChange("panRightEnabled", "panStopEnabled", "panLeftEnabled", tiltDownEnabled, tiltUpEnabled, downRight, upRight, panRight, 'Pan camera right')
        elif faceCenterX - videoWidthCenter < centerThreshold * -1:
            directionChange("panLeftEnabled", "panStopEnabled", "panRightEnabled", tiltDownEnabled, tiltUpEnabled, downLeft, upLeft, panLeft, 'Pan camera left')
        
        if faceCenterY - videoHeightCenter < centerThreshold and faceCenterY - videoHeightCenter > centerThreshold * -1:
            directionChange("tiltStopEnabled", "tiltUpEnabled", "tiltDownEnabled", panRightEnabled, panLeftEnabled, panRight, panLeft, stop, 'Tilt stopped')
        elif faceCenterY - videoHeightCenter > centerThreshold:
            directionChange("tiltDownEnabled", "tiltStopEnabled", "tiltUpEnabled", panRightEnabled, panLeftEnabled, downRight, downLeft, tiltDown, 'Tilt camera down')
        elif faceCenterY - videoHeightCenter < centerThreshold * -1:
            directionChange("tiltUpEnabled", "tiltStopEnabled", "tiltDownEnabled", panRightEnabled, panLeftEnabled, upRight, upLeft, tiltUp, 'Tilt camera up')

        #Stops the camera if object is sufficiently centered.
        if tiltStopEnabled == True and panStopEnabled == True and allStop == False:
            print('All stop')
            allStop = True
        elif tiltStopEnabled == False or panStopEnabled == False:
            if allStop == True:
                allStop = False
    else:
        if allStop == False:
            ser.write(stop)
            allStop = True
            print("All stop")
            tiltDownEnabled = False
            tiltUpEnabled = False
            panLeftEnabled = False
            panRightEnabled = False
            tiltStopEnabled = True
            panStopEnabled = True

    #for (x, y, w, h) in Face:                                                                                          #Shows all detections.
    #    cv2.rectangle(Frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
    
    cv2.imshow("Camera Face Detection", Frame)
    cv2.waitKey(1)
