# Halcyon-9 Plate Reader Manual

The Halcyon-9 is the absorbance plate reader in room B14. It reads 96-well and
384-well plates. The measuring range is 340 to 850 nm. The maximum plate height
is 25 mm.

## Start-up

Switch the reader on and wait 15 minutes for the lamp to warm up before the first
read of the day. A read before warm-up gives drifting values.

## Calibration

Calibrate the reader every 30 days with the blue reference plate. Write the
result in the calibration book next to the instrument. A reader that is more than
30 days past calibration must not be used for customer work.

## Error codes

- E42: the lid is open. Close the lid and start the read again.
- E17: lamp failure. Replace the lamp. A lamp lasts 2,000 hours of use.
- E08: plate not detected. Take the plate out and put it back in, with well A1 at
  the top left.

## Cleaning

Wipe the plate stage with 70% ethanol once a week. Never use bleach on the stage,
because it damages the optical window.

## Data export

Results export as CSV through the USB-C port on the front panel or to the network
share named `halcyon-results`. Only a service engineer may update the firmware.
