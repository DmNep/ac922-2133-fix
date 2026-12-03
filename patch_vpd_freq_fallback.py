path = "/work/op-build-2.3/output/build/hostboot-f2e3da84cd62ad2877d75b73125148245fdebcf4/src/import/chips/p9/procedures/hwp/accessors/p9_get_mem_vpd_keyword.C"

with open(path) as f:
    content = f.read()

# 1) Add console include for debug visibility (same pattern used elsewhere this session).
anchor_inc = '''#include <stdint.h>
#include <fapi2.H>
#include <p9_get_mem_vpd_keyword.H>'''
assert anchor_inc in content, "include anchor not found"
replacement_inc = '''#include <stdint.h>
#include <fapi2.H>
#include <p9_get_mem_vpd_keyword.H>
#include <console/consoleif.H>'''
content = content.replace(anchor_inc, replacement_inc, 1)

# 2) Fallback: if no VPD mapping row exists for the exact requested frequency (e.g. 2133
# MT/s, which this board's VPD plug-rule table doesn't cover for the current rank/mcs
# combination after the DIMM reshuffle), try progressively HIGHER calibrated frequencies
# (2400, then 2666) for the same mcs/rank and reuse that keyword's AC-timing data.
# Rationale (user-approved, explicit request to make 2133 operation work): tRCD/tRFC/tRP/etc
# are physical DRAM time constraints, not frequency-derived; running the DRAM clock SLOWER
# (2133) than the bin the timing data was calibrated for (2400/2666) only adds timing margin,
# never removes it. The unsafe direction would be reusing a slower bin's timings at a faster
# actual clock, which this does not do (we only look at HIGHER table frequencies as fallback,
# never lower).
anchor = '''                // Look for a match
                if ( (l_mcsMask  &
                      (((l_mapping[l_index].mcsMaskMSB) << 8) | //endian sensitive
                       l_mapping[l_index].mcsMaskLSB))  &&
                     (l_rankMask &
                      (((l_mapping[l_index].rankMaskMSB) << 8) | //endian sensitive
                       l_mapping[l_index].rankMaskLSB)) &&
                     (l_freqMask & l_mapping[l_index].freqMask) )
                {
                    // This row covers mca, ranks, and freq
                    l_second = l_mapping[l_index].keywordChar;
                    break;
                }
            }
        }

        // Was a matching row found?'''
assert anchor in content, "match-loop anchor not found"

replacement = '''                // Look for a match
                if ( (l_mcsMask  &
                      (((l_mapping[l_index].mcsMaskMSB) << 8) | //endian sensitive
                       l_mapping[l_index].mcsMaskLSB))  &&
                     (l_rankMask &
                      (((l_mapping[l_index].rankMaskMSB) << 8) | //endian sensitive
                       l_mapping[l_index].rankMaskLSB)) &&
                     (l_freqMask & l_mapping[l_index].freqMask) )
                {
                    // This row covers mca, ranks, and freq
                    l_second = l_mapping[l_index].keywordChar;
                    break;
                }
            }

            // Added locally, user-approved: no row matched at the exact requested frequency.
            // Fall back to the nearest HIGHER calibrated frequency's keyword for the same
            // mcs/rank mask (never a lower one) -- see rationale above the function.
            if ( (0 == l_second) || (static_cast<char>(MAPPING_LAYOUT_INVALID) == l_second) )
            {
                for (uint32_t l_fbFreqIdx = l_freqTableIndex + 1;
                     l_fbFreqIdx < l_freqTableCnt;
                     l_fbFreqIdx++)
                {
                    const uint8_t l_fbFreqMask = (MAPPING_LAYOUT_FREQ_0 >> l_fbFreqIdx);
                    bool l_fbFound = false;

                    for (l_index = 0; l_index < l_indexMax; l_index++)
                    {
                        if (MAPPING_LAYOUT_LAST == l_mapping[l_index].keywordChar)
                        {
                            break;
                        }

                        if ( (l_mcsMask  &
                              (((l_mapping[l_index].mcsMaskMSB) << 8) |
                               l_mapping[l_index].mcsMaskLSB))  &&
                             (l_rankMask &
                              (((l_mapping[l_index].rankMaskMSB) << 8) |
                               l_mapping[l_index].rankMaskLSB)) &&
                             (l_fbFreqMask & l_mapping[l_index].freqMask) )
                        {
                            l_second = l_mapping[l_index].keywordChar;
                            l_fbFound = true;
                            break;
                        }
                    }

                    CONSOLE::displayf(NULL,
                             "DEBUGFREQ vpd_keyword_fallback mcs=%d wanted_freq=%d try_freq=%d found=%d keyword=%c%c",
                             (int)l_mcsPos, (int)i_vpd_info.iv_freq_mhz,
                             (int)l_freqTable[l_fbFreqIdx], (int)l_fbFound, l_first,
                             l_fbFound ? l_second : '?');

                    if (l_fbFound)
                    {
                        break;
                    }
                }
            }
        }

        // Was a matching row found?'''

content = content.replace(anchor, replacement, 1)

with open(path, 'w') as f:
    f.write(content)
print("patched p9_get_mem_vpd_keyword.C: added higher-frequency VPD keyword fallback for 2133 MT/s")
