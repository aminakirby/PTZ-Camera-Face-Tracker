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
#adjustments back to the camera via UDP. It will also adjust the camera pan and tilt speed depending on how far away
#the detected face or body is from the center of the frame. This was initially designed to work with our Q-SYS PTZ cameras;
#however the same code can be modified to use with any PTZ camera that intakes UDP, TCP or HTTP commands.
#It is best run off of a mini Desktop(such as an Intel NUC or Mac Mini) using an HDMI -> USB capture card.
#This script also includes a timer which will shut off the script at 12:55AM each evening so that the device running the
#script can restart. In my use-case, the device was set to auto-run this script once it has restart.

import cv2
import socket
import time as t
import _thread
from datetime import datetime
#import tensorflow as tf                                                                                                        #I've had plans to implement a true neural network rather than an object detection classifier- to be continued.

#Network & UDP Parameters
sendIPAddress = "CAMERA_IP_HERE"
receiveIPAddress = "SERVER_IP_HERE"
sendPort = 5060
receivePort = 5090
ping = "~"
format = "ascii"
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
bindSuccess = False
data = ''

#OpenCV Parameters
videoWidth = 1280
videoHeight = 720
videoWidthCenter = videoWidth/2
videoHeightCenter = videoHeight/2
centerThreshold = 100                                                                                                           #Object centered tolerance in number of pixels. Adjust this as needed per classroom.
centerThresholdMid = 200                                                                                                        #Object mid-centered tolerance in number of pixels. Adjust this as needed per classroom.
centerThresholdFar = 300                                                                                                        #Object far-centered tolerance in number of pixels. Adjust this as needed per classroom.
minSize = 10                                                                                                                    #Minimum size of detected object in number of pixels. Adjust this as needed per classroom.
maxSize = 150                                                                                                                   #Maximum size of detected object in number of pixels. Adjust this as needed per classroom.

#PTZ Camera Direction, Zoom and Pan/Tilt Speed Commands
left = 'l'
right = 'r'
down = 'd'
up = 'u'
zoomIn = 'i'
zoomOut = 'o'
zoomStop = 'z'
panStop = 'p'
tiltStop = 't'
ptSpeedHigh = '1'
ptSpeedMid = '2'
ptSpeedLow = '3'
stop = 's'
reset = 'R'

#PTZ Camera Direction, Zoom and Pan/Tilt Speed Tokens
trackingEnabled = False
panRightEnabled = False
panLeftEnabled = False
tiltUpEnabled = False
tiltDownEnabled = False
zoomInEnabled = False
zoomOutEnabled = False
panStopEnabled = True
tiltStopEnabled = True
zoomStopEnabled = True
ptSpeedHighEnabled = False
ptSpeedMidEnabled = False
ptSpeedLowEnabled = True
allStopEnabled = True
resetEnabled = False

#Time Variables
time = 0
pastTimePing = 0
pastTimeShutdown = 0
noObjectTime = 0
shutdownTime = '00:55'

#Camera Reset Variabls
numNoObjectFrames = 0
resetTime = 10

#Object Detection Classifiers
#face_cascade = cv2.CascadeClassifier('HAARCASCASE_MCS_UPPERBODY.XML FILEPATH_HERE')
face_cascade = cv2.CascadeClassifier('HAARCASCASE_FRONTALFACE_DEFAULT.XML FILEPATH_HERE')                                       #This works best with either the haarcascade_frontalface_default or haarcascade_mcs_upperbody XML files 

#Webcam Capture Parameters
camera = cv2.VideoCapture(0)
camera.set(3,videoWidth)
camera.set(4,videoHeight)

#UDP Direction Logic
def directionChange(tokenEnable, tokenDisable1, tokenDisable2, command, message):
    if globals()[tokenEnable] == False:
        s.sendto(command.encode(format),(sendIPAddress,sendPort))
        globals()[tokenEnable] = True
        globals()[tokenDisable1] = False
        globals()[tokenDisable2] = False
        print(message,"Command:",command)

#UDP Listener
def udpListen():
    global data
    while True:
        data_raw, addr = s.recvfrom(1024)
        data = data_raw.decode(format)

while bindSuccess == False:                                                                                                     #Bind to specified IP address & port.
    try:
        s.bind((receiveIPAddress,receivePort))
    except:
        bindSuccess = False
        print("Bind fail, attemping again...")
        t.sleep(1)
    else:
        bindSuccess = True
        print("Bind success")

try:                                                                                                                            #Creates a thread for listening to new UDP messages sent from Q-SYS core.
    _thread.start_new_thread(udpListen, ())
except:
    print("Start thread failed")
    quit()

while True:
    time = t.time()

    if data:                                                                                                                    #When tracking is enabled on the Q-SYS touch panel, an 'e' is sent from Q-SYS to the Mac Mini to start tracking.
        if data == 'e':
            trackingEnabled = True
            print('Tracking Start')
        if data == 'E':                                                                                                         #When tracking is disabled on the Q-SYS touch panel, an 'E' is sent from Q-SYS to the Mac Mini to stop tracking.
            trackingEnabled = False
            print('Tracking Stop')
            numNoObjectFrames = 0                                                                                               #Resets count for number of seconds passed with no objects detected in camera frame.
            resetEnabled = False            
        data = ''

    if trackingEnabled:
        if time - pastTimePing >= 1:                                                                                            #Pings Q-SYS core every 1 second when tracking is enabled.
            pastTimePing = time
            s.sendto(ping.encode(format),(sendIPAddress,sendPort))

        (grabbed, Frame) = camera.read()                                                                                        #Captures frame from camera.
        
        GrayFrame = cv2.cvtColor(Frame, cv2.COLOR_BGR2GRAY)                                                                     #Converts captured camera frame to grayscale.
        
        Face = face_cascade.detectMultiScale(GrayFrame, 1.1, 4, 0, (minSize,maxSize))                                           #Processes grayscale image with object detection classifier.

        if type(Face) != tuple:                                                                                                 #Shows only the first detection if one exists. No detection results in a tuple.
            cv2.rectangle(Frame, (Face[0][0], Face[0][1]), (Face[0][0]+Face[0][2], Face[0][1]+Face[0][3]), (0, 255, 0), 2) 
            
            faceCenterX = Face[0][0] + (Face[0][2] / 2)                                                                         #Calculates center X coordinate for first detected object in the frame.
            faceCenterY = Face[0][1] + (Face[0][3] / 2)                                                                         #Calculates center Y coordinate for first detected object in the frame.

            #print('Face Position (x,y):',faceCenterX,faceCenterY)                                                              #Prints center coordinates of detection.

            xDistanceFromCenter = faceCenterX - videoWidthCenter
            yDistanceFromCenter = faceCenterY - videoHeightCenter

            #Logic for changing PTZ camera pan/tilt speed based on distance of detected object from center of camera frame.
            if xDistanceFromCenter > centerThresholdFar or xDistanceFromCenter < centerThresholdFar * -1 or yDistanceFromCenter > centerThresholdFar or yDistanceFromCenter < centerThresholdFar * -1:
                directionChange("ptSpeedHighEnabled", "ptSpeedMidEnabled", "ptSpeedLowEnabled", ptSpeedHigh, "Speed High")
            elif xDistanceFromCenter > centerThresholdMid or xDistanceFromCenter < centerThresholdMid * -1 or yDistanceFromCenter > centerThresholdMid or yDistanceFromCenter < centerThresholdMid * -1:
                directionChange("ptSpeedMidEnabled", "ptSpeedHighEnabled", "ptSpeedLowEnabled", ptSpeedMid, "Speed Mid")
            else:
                directionChange("ptSpeedLowEnabled", "ptSpeedHighEnabled", "ptSpeedMidEnabled", ptSpeedLow, "Speed Low")

            if xDistanceFromCenter < centerThreshold and xDistanceFromCenter > centerThreshold * -1:                            #Logic for changing PTZ camera directions based on X coordinate of detected object in camera frame.
                directionChange("panStopEnabled", "panLeftEnabled", "panRightEnabled", panStop, "Pan Stop")
            elif xDistanceFromCenter > centerThreshold:
                directionChange("panRightEnabled", "panLeftEnabled", "panStopEnabled", right, "Pan Right")
            elif xDistanceFromCenter < centerThreshold * -1:
                directionChange("panLeftEnabled", "panRightEnabled", "panStopEnabled", left, "Pan Left")
            
            if yDistanceFromCenter < centerThreshold and yDistanceFromCenter > centerThreshold * -1:                            #Logic for changing PTZ camera directions based on Y coordinate of detected object in camera frame.
                directionChange("tiltStopEnabled", "tiltDownEnabled", "tiltUpEnabled", tiltStop, "Tilt Stop")
            elif yDistanceFromCenter > centerThreshold:
                directionChange("tiltDownEnabled", "tiltUpEnabled", "tiltStopEnabled", down, "Tilt Down")
            elif yDistanceFromCenter < centerThreshold * -1:
                directionChange("tiltUpEnabled", "tiltDownEnabled", "tiltStopEnabled", up, "Tilt Up")

            if tiltStopEnabled == True and panStopEnabled == True and allStopEnabled == False:                                  #Logic for allStop token.
                allStopEnabled = True
            elif tiltStopEnabled == False or panStopEnabled == False and allStopEnabled == True:
                allStopEnabled = False

            numNoObjectFrames = 0                                                                                               #Resets count for number of seconds passed with no objects detected in camera frame.
            resetEnabled = False            
        else:
            if time - noObjectTime >= 1:                                                                                        #If number of seconds with no objects detected in camera frame reaches the resetTime value, then Q-SYS camera preset 1 is recalled.
                noObjectTime = time
                numNoObjectFrames += 1
                if numNoObjectFrames >= resetTime and resetEnabled == False:
                    resetEnabled = True
                    s.sendto(reset.encode(format),(sendIPAddress,sendPort))
                    print("Camera Reset","Command:",reset)

            if allStopEnabled == False:                                                                                         #Stops all direction changes if no object is detected.
                s.sendto(stop.encode(format),(sendIPAddress,sendPort))
                print("All Stop","Command:",stop)
                allStopEnabled = True
                tiltStopEnabled = True
                panStopEnabled = True
                zoomStopEnabled = True
                tiltDownEnabled = False
                tiltUpEnabled = False
                panLeftEnabled = False
                panRightEnabled = False
                zoomInEnabled = False
                zoomOutEnabled = False

        #for (x, y, w, h) in Face:                                                                                              #Shows all detections.
        #    cv2.rectangle(Frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
        
        cv2.imshow("Camera Face Detection", Frame)                                                                              #Shows camera frame with detected object rectangle if available.
        cv2.waitKey(1)

    if time - pastTimeShutdown >= 1:                                                                                            #Used to end script before Mac Mini restarts @ 1:00AM.
        pastTimeShutdown = time
        if datetime.now().time().strftime('%H:%M') == shutdownTime:
            break

camera.release()
cv2.destroyAllWindows()
exit()
