import timeline_service from './timeline_service'
import areas from './data'
import { era_rows_for } from './era_data'

timeline_service.processTimelines(areas)
var global={areas}
global.min=areas[0].min
global.max=areas[0].max
areas.forEach((area, i)=>{
  if(area.min<global.min){
    global.min=area.min;
  }
  if(area.max>global.max){
    global.max=area.max;
  }
})
global.span=global.max-global.min;
// 给每个区域挂上要叠加的年号行（中国=年号，东亚=日本年号，其余为空）
areas.forEach((area)=>{
  area.era_rows = era_rows_for(area.name)
})

export default global